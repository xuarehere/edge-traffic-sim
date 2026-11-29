#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T3 仿真 Web 控制平台后端（FastAPI）。

设计要点（对应部署约束）：
- 项目根目录作为 SIM_ROOT（web_console/ 的上一级），cwd 固定在项目根；
- 所有仿真命令只以【安全参数列表】调用 `docker compose`，绝不拼接 shell 字符串；
- 后端生成 UUID run id；产物写入 <root>/output/web_runs/<id>/（容器内
  /workspace/output/web_runs/<id>/，由 docker-compose 卷映射回宿主机）；
- 运行状态用标准库 JSON 持久化到各 run 目录的 metadata.json（无数据库）；
- 单任务运行：同一时刻只允许一个正在执行的 run，其余 409 拒绝；
- 取消通过安全终止子进程实现（POSIX 用进程组，Windows 回退 terminate）；
- 网页由本服务静态托管（web_console/static/）。
"""
from __future__ import annotations

import asyncio
import csv
import json
import os
import re
import signal
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

# ---- 路径常量 ----
# SIM_ROOT = 项目根目录（本文件所在 web_console/ 的上一级）
SIM_ROOT: Path = Path(__file__).resolve().parent.parent
WEB_RUNS_REL: Path = Path("output") / "web_runs"
WEB_RUNS_DIR: Path = SIM_ROOT / WEB_RUNS_REL
STATIC_DIR: Path = Path(__file__).resolve().parent / "static"

# 允许通过 artifacts 接口读取的产物（白名单，防止任意文件读取）
ALLOWED_ARTIFACTS = {"demo_runtime.log", "episode_metrics.csv",
                     "env_metrics.csv", "edge_demo.mp4"}

# 仿真可接受的范围（与后端严格校验一致）
EPISODES_MIN, EPISODES_MAX = 1, 4
SEED_MIN, SEED_MAX = 0, 2147483647
PROFILE_LABELS = {
    "baseline": "基准：需求 1.0× · CAV 100%",
    **{"demand_%s" % rate: "交通需求 %s× · CAV 100%%" % rate
       for rate in ("0.2", "0.4", "0.6", "0.8", "1.0", "1.2", "1.4")},
    **{"cav_%s" % rate: "CAV 渗透率 %s%% · 需求 1.0×" % str(float(rate) * 100).rstrip("0").rstrip(".")
       for rate in ("0.0", "0.2", "0.4", "0.6", "0.8", "1.0")},
}
PROFILE_NAMES = tuple(PROFILE_LABELS)

# 运行状态机
RUN_PENDING, RUN_RUNNING = "pending", "running"
RUN_COMPLETED, RUN_FAILED, RUN_CANCELLED = "completed", "failed", "cancelled"
RUN_ACTIVE = {RUN_PENDING, RUN_RUNNING}


def now_iso() -> str:
    """当前 UTC ISO 时间字符串。"""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def utc_to_local(iso: str) -> str:
    """把 UTC ISO 时间转换为本地时间字符串（仅用于展示）。"""
    try:
        dt = datetime.fromisoformat(iso).astimezone()
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return iso


# ---- Pydantic 请求模型：拒绝未允许的字段 ----
PYDANTIC_V2 = hasattr(BaseModel, "model_validate")


class RunCreate(BaseModel):
    # 当前部署依赖锁定为 Pydantic v2；这个条件分支也允许在仍使用 v1 的
    # 开发环境中完成相同的额外字段拒绝。两个配置不能在 Pydantic v2 中并存。
    if PYDANTIC_V2:
        model_config = ConfigDict(extra="forbid")
    else:
        class Config:
            extra = "forbid"

    episodes: int = Field(ge=EPISODES_MIN, le=EPISODES_MAX)
    seed: int = Field(ge=SEED_MIN, le=SEED_MAX)
    profile: Literal[
        "baseline", "demand_0.2", "demand_0.4", "demand_0.6", "demand_0.8",
        "demand_1.0", "demand_1.2", "demand_1.4", "cav_0.0", "cav_0.2",
        "cav_0.4", "cav_0.6", "cav_0.8", "cav_1.0"
    ] = "baseline"


# ---- 运行状态（内存 + 磁盘 metadata.json） ----
class Run:
    """单个仿真的运行状态。subscribers 为 SSE 事件队列。"""

    def __init__(self, run_id: str, episodes: int, seed: int,
                 profile: str = "baseline") -> None:
        self.id: str = run_id
        self.episodes: int = episodes
        self.seed: int = seed
        self.profile: str = profile
        self.status: str = RUN_PENDING
        self.progress: int = 0
        self.created_at: str = now_iso()
        self.updated_at: str = self.created_at
        self.last_log: str = "任务已创建，等待启动…"
        self.logs: List[str] = []       # 逐行日志（内存，供展示）
        self.metrics: Dict[str, Any] = {}  # 完成时从 CSV 解析的指标卡数据
        self.subscribers: List[asyncio.Queue] = []  # SSE 订阅队列

    @property
    def output_dir(self) -> Path:
        return WEB_RUNS_DIR / self.id

    @property
    def metadata_path(self) -> Path:
        return self.output_dir / "metadata.json"

    def to_dict(self) -> Dict[str, Any]:
        """序列化为 API 返回的 run 对象。"""
        return {
            "id": self.id,
            "status": self.status,
            "progress": self.progress,
            "episodes": self.episodes,
            "seed": self.seed,
            "profile": self.profile,
            "profile_label": PROFILE_LABELS.get(self.profile, self.profile),
            "created_at": utc_to_local(self.created_at),
            "updated_at": utc_to_local(self.updated_at),
            "last_log": self.last_log,
            "metrics": self.metrics,
            "artifacts": [a for a in ALLOWED_ARTIFACTS
                          if (self.output_dir / a).exists()],
            "output_dir": str(WEB_RUNS_REL / self.id),
        }

    # ---- 磁盘持久化（标准库 JSON） ----
    def persist(self) -> None:
        data = {
            "id": self.id,
            "status": self.status,
            "progress": self.progress,
            "episodes": self.episodes,
            "seed": self.seed,
            "profile": self.profile,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_log": self.last_log,
            "metrics": self.metrics,
        }
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.metadata_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                           encoding="utf-8")
            tmp.replace(self.metadata_path)
        except OSError:
            pass  # 持久化失败不影响内存运行，仅记录

    def push(self, message: str, level: str = "info") -> None:
        """追加一条日志并推送快照到所有 SSE 订阅者。"""
        self.logs.append(message)
        if len(self.logs) > 400:
            self.logs = self.logs[-400:]
        self.last_log = message
        self.updated_at = now_iso()
        self.persist()
        payload = json.dumps({"type": "snapshot", "run": self.to_dict(),
                              "log": message, "level": level},
                             ensure_ascii=False)
        for q in self.subscribers:
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass

    def finish(self) -> None:
        """发送结束哨兵给订阅者（SSE 可据此断开）。"""
        self.persist()
        payload = json.dumps({"type": "run_end", "run": self.to_dict()},
                             ensure_ascii=False)
        for q in self.subscribers:
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass


# ---- 运行管理器（单任务 + 磁盘索引加载） ----
class RunManager:
    def __init__(self) -> None:
        self.runs: Dict[str, Run] = {}
        self.active_run_id: Optional[str] = None
        self._active_task: Optional[asyncio.Task] = None
        self._process: Optional[asyncio.subprocess.Process] = None

    def load_from_disk(self) -> None:
        """重启后扫描 output/web_runs/*/metadata.json，恢复历史元数据。"""
        if not WEB_RUNS_DIR.is_dir():
            return
        for meta in sorted(WEB_RUNS_DIR.glob("*/metadata.json"),
                           key=lambda p: p.stat().st_mtime):
            try:
                data = json.loads(meta.read_text(encoding="utf-8"))
                run = Run(data["id"], data["episodes"], data["seed"],
                          data.get("profile", "baseline"))
                run.status = data.get("status", RUN_FAILED)
                run.progress = data.get("progress", 0)
                run.created_at = data.get("created_at", run.created_at)
                run.updated_at = data.get("updated_at", run.updated_at)
                run.last_log = data.get("last_log", run.last_log)
                run.metrics = data.get("metrics", {})
                # 服务重启前已经产出有效视频的任务，应恢复为已完成；不能仅因
                # docker compose 外层进程晚退出就被误判为失败。
                if run.status in RUN_ACTIVE:
                    video = run.output_dir / "edge_demo.mp4"
                    if video.is_file() and video.stat().st_size > 0:
                        run.status = RUN_COMPLETED
                        run.progress = 100
                        run.last_log = "检测到已生成的视频产物，任务恢复为已完成。"
                        self._parse_metrics(run)
                    else:
                        run.status = RUN_FAILED
                        run.last_log = "服务重启，原运行状态已终止。"
                # 恢复日志：优先读 demo_runtime.log 尾部
                log_file = run.output_dir / "demo_runtime.log"
                if log_file.exists():
                    lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
                    run.logs = lines[-200:]
                    if not run.metrics and run.status == RUN_COMPLETED:
                        self._parse_metrics(run)
                self.runs[run.id] = run
            except Exception:
                continue  # 跳过损坏的 metadata

    # ---- CRUD ----
    def get(self, run_id: str) -> Optional[Run]:
        run = self.runs.get(run_id)
        if run is not None:
            self._reconcile_artifacts(run)
        return run

    def list_runs(self) -> List[Dict[str, Any]]:
        for run in self.runs.values():
            self._reconcile_artifacts(run)
        return [r.to_dict() for r in
                sorted(self.runs.values(), key=lambda r: r.created_at, reverse=True)]

    def _reconcile_artifacts(self, run: Run) -> None:
        """以已经落盘的真实产物校正状态，避免 Compose 外层迟退造成假运行。"""
        if run.status not in RUN_ACTIVE:
            return
        video = run.output_dir / "edge_demo.mp4"
        env_csv = run.output_dir / "env_metrics.csv"
        if not (video.is_file() and video.stat().st_size > 0 and env_csv.is_file()):
            return
        self._parse_metrics(run)
        run.status = RUN_COMPLETED
        run.progress = 100
        run.push("检测到已落盘的视频和指标，任务已完成。")
        run.finish()
        if run.id == self.active_run_id:
            # 视频生成已完成；仅清理仍在等待退出的 docker compose 外层命令。
            self._terminate()
            self._reset_active()

    def is_busy(self) -> bool:
        return self.active_run_id is not None

    def create(self, episodes: int, seed: int, profile: str) -> Run:
        if self.is_busy():
            raise HTTPException(status_code=409,
                                detail="已有运行正在执行，请等待其完成或取消。")
        run = Run(uuid.uuid4().hex, episodes, seed, profile)
        run.output_dir.mkdir(parents=True, exist_ok=True)
        run.persist()
        self.runs[run.id] = run
        self.active_run_id = run.id
        self._active_task = asyncio.create_task(self._execute(run))
        return run

    # ---- 日志解析：更新 status / progress ----
    _EP_RE = re.compile(r"---- episode (\d+)/(\d+)")
    _EP_DONE_RE = re.compile(r"episode (\d+) 完成")
    _STEP_RE = re.compile(r"控制步进度：(\d+)/(\d+)")
    _CHECKPOINT_RE = re.compile(r"checkpoint 加载成功")
    _VIDEO_RE = re.compile(r"\[OK\] 视频已生成")

    def _parse_line(self, run: Run, line: str) -> Optional[str]:
        """根据 stdout 日志行更新任务状态/进度，返回应展示给用户的日志消息。

        只更新状态与进度，不在本方法内 push——由 _execute 对每一行只 push 一次。
        返回 None 表示无特殊展示消息，调用方应直接展示原始日志行。
        """
        low = line.lower()
        if self._CHECKPOINT_RE.search(line):
            if run.progress < 8:
                run.progress = 8
            return "checkpoint 已加载"
        m = self._EP_RE.search(line)
        if m and run.status in RUN_ACTIVE:
            ep, total = int(m.group(1)), int(m.group(2))
            # 进度区间：0-8 启动/checkpoint，8-90 逐 episode，90-100 渲染收尾
            run.progress = max(run.progress, 8 + int((ep - 1) / total * 82))
            return "Episode %d/%d 开始" % (ep, total)
        m = self._EP_DONE_RE.search(line)
        if m and run.status in RUN_ACTIVE:
            run.progress = min(run.progress + 82 // max(run.episodes, 1),
                               max(run.progress, 8 +
                                   int(m.group(1) / max(run.episodes, 1) * 82)))
            return "Episode %d/%d 完成" % (int(m.group(1)), run.episodes)
        m = self._STEP_RE.search(line)
        if m and run.status in RUN_ACTIVE:
            step, total = int(m.group(1)), int(m.group(2))
            # 8-90% 为真实控制步；保留 90-100% 给渲染和视频合成。
            run.progress = max(run.progress, 8 + int(step / total * 82))
            return "真实仿真：控制步 %d/%d" % (step, total)
        if self._VIDEO_RE.search(line):
            run.progress = 95
            return "视频渲染完成"
        if "ERROR[" in line or "Traceback" in line or "error:" in low:
            if run.status in RUN_ACTIVE:
                run.status = RUN_FAILED
                run.progress = 100
            return None
        # 其他行：不改变状态，展示原始日志行
        return None

    def _parse_metrics(self, run: Run) -> None:
        """读取运行产物中的交通指标与回合步数。

        ``render_demo.py`` 的 ``episode_metrics.csv`` 记录视频帧数和回合步数；
        真实交通指标由环境侧写入 ``env_metrics.csv``。两者合并后供前端展示。
        """
        ep_csv = run.output_dir / "episode_metrics.csv"
        try:
            episode_row: Dict[str, str] = {}
            if ep_csv.exists() and ep_csv.stat().st_size:
                with ep_csv.open(newline="", encoding="utf-8") as f:
                    rows = list(csv.DictReader(f))
                if rows:
                    episode_row = rows[-1]

            env_row: Dict[str, str] = {}
            env_csv = run.output_dir / "env_metrics.csv"
            if env_csv.exists() and env_csv.stat().st_size:
                with env_csv.open(newline="", encoding="utf-8") as f:
                    rows = list(csv.DictReader(f))
                if rows:
                    env_row = rows[-1]

            run.metrics = {
                "avg_speed": env_row.get("avg_speed", "N/A"),
                "avg_wait_time": env_row.get("avg_wait_time", "N/A"),
                "avg_travel_time": env_row.get("ave_travel_time", "N/A"),
                "avg_fuel_consumption": env_row.get("avg_fuel_consumption", "N/A"),
                "throughput": env_row.get("output", "N/A"),
                "steps": episode_row.get("steps", "N/A"),
                "episodes": str(run.episodes),
                "seed": str(run.seed),
                "profile": episode_row.get("profile", run.profile),
                "traffic_demand_multiplier": episode_row.get("traffic_demand_multiplier", "N/A"),
                "cav_penetration_rate": episode_row.get("cav_penetration_rate", "N/A"),
            }
        except Exception:
            run.metrics = {}

    async def _watch_artifacts(self, run: Run,
                               proc: asyncio.subprocess.Process) -> None:
        """以真实产物作为完成判据，规避 ARM64 Docker Compose 外层迟迟不退出。"""
        video = run.output_dir / "edge_demo.mp4"
        while proc.returncode is None and run.status in RUN_ACTIVE:
            if video.is_file() and video.stat().st_size > 0:
                self._parse_metrics(run)
                run.status = RUN_COMPLETED
                run.progress = 100
                run.push("视频和指标已落盘，任务已完成。")
                run.finish()
                # 渲染容器已完成；仅终止还在等待的 docker compose 外层进程。
                self._terminate()
                return
            await asyncio.sleep(2)

    async def _tail_runtime_log(self, run: Run,
                                proc: asyncio.subprocess.Process) -> None:
        """把容器内真实运行日志逐行推送给网页。

        Docker Compose 在部分 ARM64 环境中不会稳定转发容器 stdout；而
        ``demo_runtime.log`` 位于已挂载的 output 目录，能可靠反映推理进度。
        """
        log_path = run.output_dir / "demo_runtime.log"
        offset = 0
        partial = ""
        while proc.returncode is None and run.status in RUN_ACTIVE:
            try:
                if log_path.is_file():
                    with log_path.open("r", encoding="utf-8", errors="replace") as f:
                        f.seek(offset)
                        chunk = f.read()
                        offset = f.tell()
                    if chunk:
                        parts = (partial + chunk).split("\n")
                        partial = parts.pop()
                        for raw_line in parts:
                            line = raw_line.strip()
                            if not line:
                                continue
                            summary = self._parse_line(run, line)
                            # 清楚标明来源，让演示者知道这不是网页假进度。
                            run.push("[仿真] " + (summary if summary is not None else line))
            except OSError:
                # 日志文件在容器刚启动或即将退出时短暂不可用，下一轮继续尝试。
                pass
            await asyncio.sleep(1)

    # ---- 执行循环（异步读取 docker compose run 输出） ----
    async def _execute(self, run: Run) -> None:
        run.status = RUN_RUNNING
        run.push("正在通过 docker compose 启动 SUMO render…")
        # 容器内输出目录（docker-compose 把 ./output 映射到 /workspace/output）
        container_out = str(Path("/workspace") / WEB_RUNS_REL / run.id)
        cmd: List[str] = [
            "docker", "compose", "run", "--rm", "sumo",
            "render",
            "--episodes", str(run.episodes),
            "--seed", str(run.seed),
            "--profile", run.profile,
            "--output-dir", container_out,
        ]
        # 进程组（POSIX）便于整组安全终止
        kwargs: Dict[str, Any] = {"cwd": str(SIM_ROOT),
                                  "stdout": asyncio.subprocess.PIPE,
                                  "stderr": asyncio.subprocess.STDOUT}
        if os.name == "posix":
            kwargs["start_new_session"] = True
        try:
            proc = await asyncio.create_subprocess_exec(*cmd, **kwargs)
        except FileNotFoundError:
            run.status = RUN_FAILED
            run.progress = 100
            run.push("无法找到 docker 可执行文件，请确认已安装并登录 Docker。", "error")
            run.finish()
            self._reset_active()
            return
        except Exception as e:  # noqa: BLE001
            run.status = RUN_FAILED
            run.progress = 100
            run.push("启动 docker compose 失败：%s" % e, "error")
            run.finish()
            self._reset_active()
            return

        self._process = proc
        run.push("容器已启动（PID %s），开始采集日志…" % proc.pid)
        assert proc.stdout is not None
        artifact_watcher = asyncio.create_task(self._watch_artifacts(run, proc))
        runtime_log_tailer = asyncio.create_task(self._tail_runtime_log(run, proc))
        try:
            async for line in proc.stdout:
                text = line.decode("utf-8", errors="replace").rstrip()
                if text:
                    # 每行只向 SSE push 一次：_parse_line 仅更新状态/进度并返回展示消息
                    msg = self._parse_line(run, text)
                    run.push(msg if msg is not None else text)
        finally:
            artifact_watcher.cancel()
            runtime_log_tailer.cancel()
            try:
                await artifact_watcher
            except asyncio.CancelledError:
                pass
            try:
                await runtime_log_tailer
            except asyncio.CancelledError:
                pass
            ret = await proc.wait()
            self._process = None

        # 依据退出码与日志判定终态
        if run.status in RUN_ACTIVE:
            if ret == 0:
                run.status = RUN_COMPLETED
                run.progress = 100
                self._parse_metrics(run)
                run.push("=== 运行完成（exit=0）===")
            else:
                run.status = RUN_FAILED
                run.progress = 100
                run.push("=== 运行异常退出（exit=%s）===" % ret, "error")
        run.persist()
        run.finish()
        self._reset_active()

    def _reset_active(self) -> None:
        self.active_run_id = None
        self._active_task = None

    def cancel(self, run_id: str) -> Run:
        run = self.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="运行不存在。")
        if run_id != self.active_run_id or run.status not in RUN_ACTIVE:
            raise HTTPException(status_code=409, detail="该运行不处于可取消状态。")
        run.status = RUN_CANCELLED
        run.push("收到取消指令，正在终止容器进程…")
        self._terminate()
        return run

    def _terminate(self) -> None:
        """安全终止当前 docker compose 子进程（进程组优先，Windows 回退 terminate）。"""
        proc = self._process
        if proc is None or proc.returncode is not None:
            return
        if os.name == "posix":
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                return
            except (ProcessLookupError, OSError):
                pass
        try:
            proc.terminate()
        except ProcessLookupError:
            pass


manager = RunManager()


# ---- FastAPI 应用 ----
@asynccontextmanager
async def lifespan(app: FastAPI):
    WEB_RUNS_DIR.mkdir(parents=True, exist_ok=True)
    manager.load_from_disk()
    yield


app = FastAPI(title="T3 仿真 Web 控制平台", version="1.0.0", lifespan=lifespan)


@app.get("/api/health")
async def health() -> Dict[str, Any]:
    """健康检查：返回服务与运行环境信息。"""
    return {
        "status": "ok",
        "sim_root": str(SIM_ROOT),
        "active_run": manager.active_run_id,
        "docker": True,
        "time": now_iso(),
    }


@app.get("/api/runs")
async def list_runs() -> Dict[str, Any]:
    """运行历史列表（含运行中任务）。"""
    return {"runs": manager.list_runs()}


@app.post("/api/runs", status_code=201)
async def create_run(body: RunCreate) -> Dict[str, Any]:
    """创建并启动一个仿真（单任务，busy 时 409）。"""
    run = manager.create(body.episodes, body.seed, body.profile)
    return run.to_dict()


@app.get("/api/runs/{run_id}")
async def get_run(run_id: str) -> Dict[str, Any]:
    run = manager.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="运行不存在。")
    return run.to_dict()


@app.get("/api/runs/{run_id}/events")
async def run_events(run_id: str, request: Request):
    """SSE：推送运行状态/日志。连接时先回放当前快照与已采集日志。"""
    run = manager.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="运行不存在。")

    async def gen():
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        run.subscribers.append(q)
        try:
            # 回放当前快照
            yield "data: %s\n\n" % json.dumps(
                {"type": "snapshot", "run": run.to_dict(),
                 "log": "--- 已连接 SSE，回放历史 ---"}, ensure_ascii=False)
            # 回放已采集日志（replay）
            for line in run.logs:
                yield "data: %s\n\n" % json.dumps(
                    {"type": "replay", "run": run.to_dict(), "log": line},
                    ensure_ascii=False)
                await asyncio.sleep(0)
            # 历史任务不会再产生新的队列事件；回放完成后显式结束，避免浏览器保留
            # 一个无意义的 SSE 长连接。
            if run.status not in RUN_ACTIVE:
                yield "data: %s\n\n" % json.dumps(
                    {"type": "run_end", "run": run.to_dict()}, ensure_ascii=False)
                return
            # 持续接收新事件
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(q.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"  # keep-alive
                    continue
                yield "data: %s\n\n" % payload
                if '"type": "run_end"' in payload:
                    break
        finally:
            if q in run.subscribers:
                run.subscribers.remove(q)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})


@app.post("/api/runs/{run_id}/cancel")
async def cancel_run(run_id: str) -> Dict[str, Any]:
    run = manager.cancel(run_id)
    return run.to_dict()


@app.get("/api/runs/{run_id}/artifacts/{name}")
async def get_artifact(run_id: str, name: str):
    """读取运行产物（仅白名单文件名）。"""
    if name not in ALLOWED_ARTIFACTS:
        raise HTTPException(status_code=404, detail="产物不存在。")
    run = manager.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="运行不存在。")
    path = run.output_dir / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="产物尚未生成。")
    media = {"edge_demo.mp4": "video/mp4"}.get(name)
    return FileResponse(path, media_type=media)


# ---- 静态网页（前端 App） ----
class NoStoreStaticFiles(StaticFiles):
    """静态资源附加 no-store 响应头，防止浏览器缓存旧版 index/app 文件。

    仅对根页面、.html/.js/.css 生效；视频/CSV 产物走 /api 路由，SSE 走
    StreamingResponse，均不经过此处，不受影响。
    """

    def file_response(self, full_path, stat_result, scope, status_code=200):
        response = super().file_response(full_path, stat_result, scope, status_code)
        # Starlette passes ``full_path`` as a string on the deployed runtime.
        # Convert it before inspecting the suffix, otherwise every static file
        # request would raise AttributeError and return HTTP 500.
        if Path(full_path).suffix.lower() in (".html", ".js", ".css"):
            response.headers["Cache-Control"] = "no-store, max-age=0"
        return response


app.mount("/", NoStoreStaticFiles(directory=str(STATIC_DIR), html=True), name="static")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
