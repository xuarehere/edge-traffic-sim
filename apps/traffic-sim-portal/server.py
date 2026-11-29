"""EdgeTrafficSim App 1 — Web Control Portal (Login + Overview + Traffic Micro-Simulation)."""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from skeleton import __version__
from skeleton.auth import extract_bearer_or_cookie_token, is_token_valid, verify_credentials
from skeleton.config import PortalConfig, load_portal_config
from skeleton.demo_engine import run_sandbox_simulation, seed_initial_demo_runs
from skeleton.sim_contract import (
    SIM_INCIDENT_NODES,
    SIM_PROFILE_META,
    SIM_RL_OBJECTIVE_META,
    SIM_ROUTING_MODE_META,
    SIM_SIGNAL_POLICY_META,
    build_ab_comparison,
    find_best_baseline_dir,
    list_sim_history,
    load_step_timeline,
    parse_sim_run_summary,
    safe_run_dir,
    validate_sim_params,
)
from skeleton.system_probe import detect_sim_backend, get_system_status

PORTAL_DIR = Path(__file__).resolve().parent
STATIC_DIR = PORTAL_DIR / "static"


@dataclass
class SimRunState:
    id: str
    episodes: int
    seed: int
    profile: str
    fps: int
    status: str
    created_at: float
    output_dir: Path
    signal_policy: str = "rl_heterognn"
    routing_mode: str = "rl_dynamic"
    rl_objective: str = "max_efficiency"
    incident_node: str = "none"
    stage: str = "Ready"
    progress_pct: int = 0
    current_episode: int = 0
    current_step: int = 0
    total_steps: int = 120
    completed_at: float = 0.0
    logs: List[str] = field(default_factory=list)
    process: Optional[subprocess.Popen] = None
    exit_code: Optional[int] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class SimRunRequest(BaseModel):
    episodes: int = Field(default=1, ge=1, le=4)
    seed: int = Field(default=1000, ge=0, le=2147483647)
    profile: str = Field(default="baseline")
    fps: int = Field(default=10, ge=5, le=15)
    signal_policy: str = Field(default="rl_heterognn")
    routing_mode: str = Field(default="rl_dynamic")
    rl_objective: str = Field(default="max_efficiency")
    incident_node: str = Field(default="none")


def create_app(cfg: Optional[PortalConfig] = None) -> FastAPI:
    """Create and configure the EdgeTrafficSim FastAPI portal application."""
    portal_cfg = cfg or load_portal_config()
    if portal_cfg.demo_mode or detect_sim_backend(portal_cfg) == "demo_sandbox":
        seed_initial_demo_runs(portal_cfg)

    app = FastAPI(title="EdgeTrafficSim Control Portal", version=__version__)
    app.state.cfg = portal_cfg
    app.state.active_sim_run = None
    app.state.sim_lock = threading.Lock()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def get_current_user(
        request: Request,
        authorization: Optional[str] = Header(None),
    ) -> str:
        c: PortalConfig = app.state.cfg
        cookie_tok = request.cookies.get(c.cookie_name)
        token = extract_bearer_or_cookie_token(cookie_tok, authorization)
        if not is_token_valid(token, c):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unauthorized. Please sign in first.",
            )
        return c.admin_username

    # ==========================================
    # 1. Meta & Authentication Endpoints
    # ==========================================
    @app.get("/api/meta")
    def get_meta():
        c: PortalConfig = app.state.cfg
        return {
            "app": "EdgeTrafficSim",
            "version": __version__,
            "demo_mode": c.demo_mode,
            "sim_backend": detect_sim_backend(c),
            "default_lang": c.default_lang,
            "node_label": c.node_label,
        }

    @app.post("/api/auth/login")
    def login(req: LoginRequest, response: Response):
        c: PortalConfig = app.state.cfg
        if verify_credentials(req.username, req.password, c):
            response.set_cookie(
                key=c.cookie_name,
                value=c.auth_secret_token,
                httponly=False,
                max_age=86400 * 7,
                samesite="lax",
                path="/",
            )
            return {
                "success": True,
                "message": "Sign-in successful",
                "token": c.auth_secret_token,
                "username": c.admin_username,
            }
        raise HTTPException(status_code=400, detail="Invalid username or password")

    @app.post("/api/auth/demo-login")
    def demo_login(response: Response):
        c: PortalConfig = app.state.cfg
        if not (c.demo_mode or detect_sim_backend(c) == "demo_sandbox"):
            raise HTTPException(status_code=403, detail="Demo quick sign-in is disabled outside sandbox mode")
        response.set_cookie(
            key=c.cookie_name,
            value=c.auth_secret_token,
            httponly=False,
            max_age=86400,
            samesite="lax",
            path="/",
        )
        return {
            "success": True,
            "message": "Sandbox demo sign-in successful",
            "token": c.auth_secret_token,
            "username": c.admin_username,
            "demo_mode": True,
        }

    @app.post("/api/auth/logout")
    def logout(response: Response):
        c: PortalConfig = app.state.cfg
        response.delete_cookie(key=c.cookie_name, path="/")
        return {"success": True, "message": "Signed out"}

    @app.get("/api/auth/me")
    def get_me(user: str = Depends(get_current_user)):
        return {"authenticated": True, "username": user}

    # ==========================================
    # 2. Platform Overview & Host Status
    # ==========================================
    @app.get("/api/system/status")
    def system_status(user: str = Depends(get_current_user)):
        return get_system_status(app.state.cfg)

    # ==========================================
    # 3. Traffic Micro-Simulation Control
    # ==========================================
    @app.post("/api/simulation/run")
    def trigger_traffic_simulation(req: SimRunRequest, user: str = Depends(get_current_user)):
        c: PortalConfig = app.state.cfg
        err = validate_sim_params(
            req.profile, req.signal_policy, req.routing_mode, req.rl_objective,
            req.incident_node, req.episodes, req.seed, req.fps,
        )
        if err:
            raise HTTPException(status_code=400, detail=err)

        with app.state.sim_lock:
            active: Optional[SimRunState] = app.state.active_sim_run
            if active and active.status == "running":
                raise HTTPException(
                    status_code=409,
                    detail="A micro-simulation run is already in progress. Please wait for completion.",
                )

            run_id = f"sim_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
            output_dir = c.runs_dir / run_id
            output_dir.mkdir(parents=True, exist_ok=True)
            backend = detect_sim_backend(c)

            run_state = SimRunState(
                id=run_id,
                episodes=req.episodes,
                seed=req.seed,
                profile=req.profile,
                fps=req.fps,
                signal_policy=req.signal_policy,
                routing_mode=req.routing_mode,
                rl_objective=req.rl_objective,
                incident_node=req.incident_node,
                status="running",
                created_at=time.time(),
                output_dir=output_dir,
                stage="Initializing 2x3 grid simulation engine...",
                progress_pct=3,
                current_episode=1,
                current_step=0,
                total_steps=req.episodes * 120,
                logs=[
                    f"Dispatching closed-loop RL micro-simulation [{run_id}] (backend={backend})",
                    f"Policy={req.signal_policy} | Routing={req.routing_mode} | Objective={req.rl_objective} | Incident={req.incident_node}",
                    f"Scenario={req.profile} | Episodes={req.episodes} | Seed={req.seed} | {req.fps} FPS",
                ],
            )
            app.state.active_sim_run = run_state

        if backend == "demo_sandbox":
            def sandbox_worker(state: SimRunState, cfg_obj: PortalConfig) -> None:
                def on_progress(pct: int, stage: str, ep: int, step_done: int) -> None:
                    state.progress_pct = max(state.progress_pct, pct)
                    state.stage = stage
                    state.current_episode = ep
                    state.current_step = step_done

                try:
                    metrics = run_sandbox_simulation(
                        output_dir=state.output_dir,
                        profile=state.profile,
                        signal_policy=state.signal_policy,
                        routing_mode=state.routing_mode,
                        rl_objective=state.rl_objective,
                        incident_node=state.incident_node,
                        episodes=state.episodes,
                        seed=state.seed,
                        fps=state.fps,
                        demo_seed_dir=cfg_obj.demo_seed_dir,
                        progress_cb=on_progress,
                        step_delay_s=0.005,
                    )
                    state.progress_pct = 100
                    state.stage = "Closed-loop RL simulation, 121-step telemetry & H.264 render complete"
                    state.completed_at = time.time()
                    state.exit_code = 0
                    state.status = "completed"
                    state.logs.append(
                        f"Completed: throughput={metrics['throughput_veh']} veh, travel={metrics['travel_time_s']}s, wait={metrics['wait_time_s']}s"
                    )
                except Exception as exc:
                    state.status = "failed"
                    state.exit_code = 1
                    state.stage = f"Sandbox simulation error: {exc}"
                    state.logs.append(f"Error: {exc}")

            threading.Thread(target=sandbox_worker, args=(run_state, c), daemon=True).start()
        else:
            cmd = [
                "docker", "compose", "run", "--rm", "sumo", "render",
                "--episodes", str(req.episodes),
                "--seed", str(req.seed),
                "--fps", str(req.fps),
                "--output-dir", f"/workspace/output/web_runs/{run_id}",
                "--profile", req.profile,
                "--signal-policy", req.signal_policy,
                "--routing-mode", req.routing_mode,
                "--rl-objective", req.rl_objective,
                "--incident-node", req.incident_node,
            ]
            proc = subprocess.Popen(
                cmd,
                cwd=str(c.sumo_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            run_state.process = proc

            def docker_collector(p: subprocess.Popen, state: SimRunState) -> None:
                try:
                    if p.stdout:
                        for line in p.stdout:
                            clean = line.strip()
                            if not clean:
                                continue
                            state.logs.append(clean)
                            if len(state.logs) > 500:
                                state.logs.pop(0)
                            m_step = re.search(r"(\d+)/(\d+)", clean)
                            if "checkpoint" in clean.lower():
                                state.progress_pct = max(state.progress_pct, 10)
                            elif m_step:
                                cur_s, tot_s = int(m_step.group(1)), max(1, int(m_step.group(2)))
                                pct = 10 + int((cur_s / tot_s) * 80)
                                state.progress_pct = max(state.progress_pct, min(90, pct))
                    p.wait()
                    state.exit_code = p.returncode
                    if p.returncode == 0:
                        state.progress_pct = 100
                        state.stage = "Closed-loop RL simulation & H.264 render complete"
                        state.completed_at = time.time()
                        state.status = "completed"
                    else:
                        state.status = "failed"
                        state.stage = f"Simulation container exited with code {p.returncode}"
                except Exception as exc:
                    state.status = "failed"
                    state.stage = f"Execution error: {exc}"
                    state.logs.append(f"Error: {exc}")

            threading.Thread(target=docker_collector, args=(proc, run_state), daemon=True).start()

        return {
            "success": True,
            "run_id": run_id,
            "backend": backend,
            "message": "Traffic micro-simulation started",
        }

    @app.get("/api/simulation/status")
    def get_simulation_status(user: str = Depends(get_current_user)):
        c: PortalConfig = app.state.cfg
        active: Optional[SimRunState] = app.state.active_sim_run
        if not active:
            video_exists = False
            latest_run = None
            if c.runs_dir.is_dir():
                videos = sorted(c.runs_dir.glob("*/edge_demo.mp4"), key=os.path.getmtime, reverse=True)
                if videos:
                    video_exists = True
                    latest_run = videos[0].parent.name
                else:
                    envs = sorted(c.runs_dir.glob("*/env_metrics.csv"), key=os.path.getmtime, reverse=True)
                    if envs:
                        latest_run = envs[0].parent.name
            return {
                "status": "idle",
                "stage": "Ready",
                "progress_pct": 0,
                "current_episode": 0,
                "current_step": 0,
                "total_steps": 120,
                "completed_at": 0.0,
                "has_recent_video": video_exists,
                "recent_run_id": latest_run,
                "logs": [],
            }

        has_video = (active.output_dir / "edge_demo.mp4").is_file()
        return {
            "run_id": active.id,
            "status": active.status,
            "stage": active.stage,
            "progress_pct": active.progress_pct,
            "current_episode": active.current_episode,
            "current_step": active.current_step,
            "total_steps": active.total_steps,
            "completed_at": active.completed_at,
            "episodes": active.episodes,
            "seed": active.seed,
            "profile": active.profile,
            "signal_policy": active.signal_policy,
            "routing_mode": active.routing_mode,
            "rl_objective": active.rl_objective,
            "incident_node": active.incident_node,
            "has_video": has_video,
            "logs": active.logs[-40:],
            "exit_code": active.exit_code,
        }

    def _resolve_run_or_404(run_id: str) -> Path:
        try:
            target = safe_run_dir(app.state.cfg.runs_dir, run_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        if not target.is_dir():
            raise HTTPException(status_code=404, detail=f"Simulation run not found: {run_id}")
        return target

    @app.get("/api/simulation/video/{run_id}")
    def get_simulation_video(run_id: str):
        run_dir = _resolve_run_or_404(run_id)
        video_path = run_dir / "edge_demo.mp4"
        if not video_path.is_file():
            raise HTTPException(status_code=404, detail="Simulation video not available")
        return FileResponse(video_path, media_type="video/mp4", headers={"Cache-Control": "no-cache"})

    @app.delete("/api/simulation/run/{run_id}")
    def delete_simulation_run(run_id: str, user: str = Depends(get_current_user)):
        active: Optional[SimRunState] = app.state.active_sim_run
        if active and active.status == "running" and active.id == run_id:
            raise HTTPException(status_code=409, detail="Cannot delete an active running simulation")
        run_dir = _resolve_run_or_404(run_id)
        shutil.rmtree(run_dir)
        if active and active.id == run_id:
            app.state.active_sim_run = None
        return {"success": True, "run_id": run_id, "message": f"Deleted simulation run {run_id}"}

    @app.get("/api/simulation/history")
    def get_simulation_history(lang: str = "en", user: str = Depends(get_current_user)):
        return {"history": list_sim_history(app.state.cfg.runs_dir, lang=lang, limit=24)}

    @app.get("/api/simulation/compare")
    def compare_simulation_runs(
        current: str,
        baseline: Optional[str] = None,
        lang: str = "en",
        user: str = Depends(get_current_user),
    ):
        cur_dir = _resolve_run_or_404(current)
        cur_sm = parse_sim_run_summary(cur_dir, lang=lang)
        base_dir = find_best_baseline_dir(app.state.cfg.runs_dir, cur_dir, cur_sm, baseline, lang=lang)
        base_sm = parse_sim_run_summary(base_dir, lang=lang) if base_dir else None
        return {"comparison": build_ab_comparison(current, cur_sm, base_dir.name if base_dir else None, base_sm, lang=lang)}

    @app.get("/api/simulation/metrics/{run_id}")
    def get_simulation_metrics(
        run_id: str,
        compare_with: Optional[str] = None,
        lang: str = "en",
        user: str = Depends(get_current_user),
    ):
        run_dir = _resolve_run_or_404(run_id)
        summary = parse_sim_run_summary(run_dir, lang=lang)
        timeline, has_real_steps, has_v3_telemetry = load_step_timeline(run_dir)

        decision_events: List[Dict[str, Any]] = []
        ev_json = run_dir / "decision_events.json"
        if ev_json.is_file():
            try:
                decision_events = (json.loads(ev_json.read_text(encoding="utf-8")) or {}).get("events", [])
            except (OSError, json.JSONDecodeError):
                decision_events = []

        peak_wait_item = max(timeline, key=lambda x: x["wait_time"]) if timeline else None
        peak_platoon = max((x["platoon_ratio"] for x in timeline), default=None)
        avg_platoon = round(sum(x["platoon_ratio"] for x in timeline) / len(timeline), 1) if timeline else None
        peak_vehicles = max((x["vehicles"] for x in timeline), default=None)

        summary["has_real_step_metrics"] = has_real_steps
        summary["has_v3_telemetry"] = has_v3_telemetry
        summary["peak_platoon_ratio"] = round(peak_platoon, 1) if peak_platoon is not None else None
        summary["avg_platoon_ratio"] = avg_platoon
        summary["peak_vehicles"] = peak_vehicles
        summary["peak_wait_step"] = peak_wait_item["step"] if peak_wait_item else None
        summary["peak_wait_sim_time"] = peak_wait_item["sim_time"] if peak_wait_item else None
        summary["peak_wait_val"] = peak_wait_item["wait_time"] if peak_wait_item else None
        summary["peak_wait_ratio"] = peak_wait_item["progress_ratio"] if peak_wait_item else 0.0

        travel_time = summary["travel_time_s"]
        imp_pct = round(((239.3 - travel_time) / 239.3) * 100.0, 1) if travel_time > 0 else 0.0
        is_zh = lang.lower().startswith("zh")
        cur_lbl = f"{summary['signal_policy_short']} ({'当前实测' if is_zh else 'Current'})"
        benchmarks = {
            "algorithms": [
                cur_lbl,
                "JointSP 基线" if is_zh else "JointSP Baseline",
                "MA2C 基线" if is_zh else "MA2C Baseline",
                "Backpressure",
            ],
            "travel_time": [round(travel_time, 1), 239.3, 261.1, 277.0],
            "wait_time": [round(summary["wait_time_s"], 2), 14.2, 18.5, 23.1],
            "fuel_consumption": [round(summary["fuel_consumption_g"], 1), 192.4, 208.6, 224.5],
            "throughput": [summary["throughput_veh"], 298, 274, 256],
            "improvement_pct": imp_pct,
        }

        history_comp: Dict[str, List[Any]] = {
            "labels": [],
            "run_ids": [],
            "travel_time": [],
            "wait_time": [],
            "fuel_consumption": [],
            "throughput": [],
        }
        if app.state.cfg.runs_dir.is_dir():
            seen = set()
            dirs = [run_dir] + [
                d for d in sorted(app.state.cfg.runs_dir.iterdir(), key=os.path.getmtime, reverse=True)
                if d.is_dir() and d != run_dir
            ]
            for d in dirs:
                if len(history_comp["labels"]) >= 6:
                    break
                sm = parse_sim_run_summary(d, lang=lang)
                if not sm["has_env_metrics"]:
                    continue
                sig = (sm["profile"], sm["signal_policy"], sm["routing_mode"], sm["rl_objective"], sm["incident_node"])
                if sig in seen and d != run_dir:
                    continue
                seen.add(sig)
                if d == run_dir:
                    tag = f"{sm['strategy_tag']} ({'当前' if is_zh else 'Current'})"
                elif sm["has_v3_config"]:
                    tag = f"{sm['strategy_tag']} · {sm['profile']}"
                else:
                    tag = f"{sm['profile']} ({d.name[-6:]})"
                history_comp["labels"].append(tag)
                history_comp["run_ids"].append(d.name)
                history_comp["travel_time"].append(sm["travel_time_s"])
                history_comp["wait_time"].append(sm["wait_time_s"])
                history_comp["fuel_consumption"].append(sm["fuel_consumption_g"])
                history_comp["throughput"].append(sm["throughput_veh"])

        base_dir = find_best_baseline_dir(app.state.cfg.runs_dir, run_dir, summary, compare_with, lang=lang)
        base_sm = parse_sim_run_summary(base_dir, lang=lang) if base_dir else None
        ab_comp = build_ab_comparison(run_id, summary, base_dir.name if base_dir else None, base_sm, lang=lang)

        return {
            "run_id": run_id,
            "has_real_step_metrics": has_real_steps,
            "has_v3_telemetry": has_v3_telemetry,
            "legacy_step_notice": (
                None if has_real_steps
                else "Legacy summary run without step_metrics.csv. Launch a new run to inspect 121-step curves."
            ),
            "decision_config": {
                "profile": summary["profile"],
                "profile_label": summary["profile_label"],
                "signal_policy": summary["signal_policy"],
                "signal_policy_label": summary["signal_policy_label"],
                "signal_policy_short": summary["signal_policy_short"],
                "routing_mode": summary["routing_mode"],
                "routing_mode_label": summary["routing_mode_label"],
                "routing_mode_short": summary["routing_mode_short"],
                "rl_objective": summary["rl_objective"],
                "rl_objective_label": summary["rl_objective_label"],
                "rl_objective_short": summary["rl_objective_short"],
                "incident_node": summary["incident_node"],
                "episodes": summary["episodes_count"],
                "fps": summary["fps"],
                "seed": summary["seed"],
            },
            "summary": summary,
            "benchmarks": benchmarks,
            "history_comparison": history_comp,
            "ab_comparison": ab_comp,
            "decision_events": decision_events,
            "dynamics": timeline,
        }

    @app.get("/api/simulation/download/video/{run_id}")
    def download_simulation_video(run_id: str):
        run_dir = _resolve_run_or_404(run_id)
        video_path = run_dir / "edge_demo.mp4"
        if not video_path.is_file():
            raise HTTPException(status_code=404, detail="Simulation video not available")
        filename = f"simulation_{run_id}.mp4"
        return FileResponse(
            video_path,
            media_type="video/mp4",
            filename=filename,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.get("/api/simulation/download/metrics/{run_id}")
    def download_simulation_metrics(run_id: str, type: str = "summary"):
        run_dir = _resolve_run_or_404(run_id)
        step_csv = run_dir / "step_metrics.csv"
        if type == "steps" and step_csv.is_file():
            filename = f"step_metrics_{run_id}.csv"
            return FileResponse(
                step_csv,
                media_type="text/csv; charset=utf-8",
                filename=filename,
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )

        content = "\ufeffcategory,metric,value\n"
        for cat, fname in (("environment", "env_metrics.csv"), ("episode", "episode_metrics.csv")):
            fpath = run_dir / fname
            if fpath.is_file():
                try:
                    with fpath.open("r", encoding="utf-8") as f:
                        rows = list(csv.DictReader(f))
                        if rows:
                            for k, v in rows[-1].items():
                                content += f"{cat},{k},{v}\n"
                except OSError:
                    pass
        if content == "\ufeffcategory,metric,value\n":
            content += f"summary,status,completed\nsummary,run_id,{run_id}\n"
        filename = f"metrics_{run_id}.csv"
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.get("/api/simulation/download/logs/{run_id}")
    def download_simulation_logs(run_id: str):
        run_dir = _resolve_run_or_404(run_id)
        log_path = run_dir / "demo_runtime.log"
        if not log_path.is_file():
            raise HTTPException(status_code=404, detail="Runtime log not found")
        filename = f"runtime_{run_id}.log"
        return FileResponse(
            log_path,
            media_type="text/plain",
            filename=filename,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # ==========================================
    # 4. Pages & Static Assets
    # ==========================================
    @app.middleware("http")
    async def static_no_stale_cache_middleware(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache, must-revalidate"
        return response

    def _render_html(html_path: Path) -> HTMLResponse:
        content = html_path.read_text(encoding="utf-8")
        css_file = STATIC_DIR / "css" / "style.css"
        js_file = STATIC_DIR / "js" / "app.js"
        css_v = str(int(css_file.stat().st_mtime)) if css_file.is_file() else "1"
        js_v = str(int(js_file.stat().st_mtime)) if js_file.is_file() else "1"
        content = content.replace('href="/static/css/style.css"', f'href="/static/css/style.css?v={css_v}"')
        content = content.replace('src="/static/js/app.js"', f'src="/static/js/app.js?v={js_v}"')
        return HTMLResponse(content, headers={"Cache-Control": "no-store, no-cache, must-revalidate"})

    @app.get("/login", response_class=HTMLResponse)
    def login_page():
        return _render_html(STATIC_DIR / "login.html")

    @app.get("/", response_class=HTMLResponse)
    def index_page():
        return _render_html(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    return app


app = create_app()
