#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CPU-only 边缘节点推理运行时（V1 + Cat checkpoint，6 信号灯 + 共享 platoon 策略）。

设计约束（对应部署要求）：
- 只做推理，不训练；explore=False；单进程；不启动 rollout worker；
- 使用 SUMO（无界面），不使用 sumo-gui；使用 SignalPlatoonEnv；
- 固定使用 V1 + Cat checkpoint（results/runs/joint_sync_v1_seed0_20260722-105557/step600），
  通过 eval_utils.CheckpointPolicyRunner 加载（Algorithm.from_state 优先，回退
  Algorithm.from_checkpoint），不重新设计 checkpoint 格式；
- 不使用 HailoRT / Hailo-8，不访问任何网络服务（仅本机 traci loopback socket）；
- 出错时按 SUMO / TraCI / Ray-RLlib / PyTorch / checkpoint / 路径 分类报告；
- 运行日志与指标写入 edge_deploy/logs/（默认 --output-dir 指向该目录）。
"""
import argparse
import csv
import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

# 固定的 V1 + Cat checkpoint（与 run_meta.json: version=V1, central_critic=false, gnn_type=cat 对应）
DEFAULT_CHECKPOINT = os.environ.get(
    "CHECKPOINT_PATH", os.path.join(PROJECT_DIR, "checkpoint", "step600"))

NET_FILE = os.path.join(PROJECT_DIR, "Environment", "network_2_3", "network23.net.xml")
ROUTE_FILE = os.path.join(PROJECT_DIR, "Environment", "network_2_3", "network23.rou.xml")
ADD_FILE = os.path.join(PROJECT_DIR, "Environment", "network_2_3", "network23.add.xml")
CFG_FILE = os.path.join(PROJECT_DIR, "Environment", "network_2_3", "network23.sumocfg")


def die(category, message, log_path=None):
    """输出分类错误并退出（ERROR[分类] 消息）。"""
    text = "ERROR[%s] %s" % (category, message)
    if log_path:
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write("\n%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
        except Exception:
            pass
    print(text, file=sys.stderr)
    sys.exit(1)


# ---- 运行前静态检查：路网/路由/附加/仿真配置 4 个文件 ----
for _label, _path in [("路网 net.xml", NET_FILE), ("路由 rou.xml", ROUTE_FILE),
                      ("附加 add.xml", ADD_FILE), ("仿真配置 sumocfg", CFG_FILE)]:
    if not os.path.exists(_path):
        die("路径", "%s 不存在：%s" % (_label, _path))

# ---- SUMO 环境检查（必须在导入 traci / Environment 之前）----
SUMO_HOME = os.environ.get("SUMO_HOME", "")
if not SUMO_HOME or not os.path.isdir(SUMO_HOME):
    die("SUMO环境", "环境变量 SUMO_HOME 未设置或路径不存在：%r。"
        "请先执行 export SUMO_HOME=/path/to/sumo（Ubuntu 源码安装通常为 "
        "/usr/share/sumo，apt 安装为 /usr/share/sumo）" % SUMO_HOME)
sys.path.append(os.path.join(SUMO_HOME, "tools"))

try:
    import torch
except Exception as e:
    die("PyTorch", "导入 torch 失败：%s。请确认已按 requirements-edge.txt 安装 torch。" % e)

try:
    import ray
    import ray.rllib  # noqa: F401  确保 RLlib 可导入（RL_module 依赖过渡期接口）
except Exception as e:
    die("Ray/RLlib", "导入 ray/rllib 失败：%s。ARM64 环境若缺少对应 wheel，请勿自动更换版本或安装，"
        "只报告缺少的依赖与建议版本（项目锁定区间 ray[rllib]>=2.10,<2.40）。" % e)

try:
    import traci
    from sumolib import checkBinary
    import gymnasium  # noqa: F401
except Exception as e:
    die("SUMO环境", "导入 traci/sumolib 失败：%s。请确认 SUMO 已安装且 SUMO_HOME/tools 在 Python 搜索路径。" % e)

try:
    from Environment.multiagent_environment import SignalPlatoonEnv
    from eval_utils import CheckpointPolicyRunner
except SystemExit as e:
    die("SUMO环境", "项目环境模块退出：%s（检查 SUMO_HOME 与路网文件）" % e)
except Exception as e:
    die("Ray/RLlib", "导入项目模块（SignalPlatoonEnv / CheckpointPolicyRunner）失败：%s。"
        "若为 RLlib API 变更（NestedDict / MultiAgentRLModuleSpec）导致，说明当前 ray 版本与项目锁定区间 "
        "[2.10, 2.40) 不符，请报告版本而非更换。" % e)


def parse_args():
    p = argparse.ArgumentParser(
        description="CPU-only 边缘推理 demo（V1+Cat checkpoint，signal_platoon 场景）")
    p.add_argument("--episodes", type=int, default=1,
                   help="运行 episode 数（默认 1；smoke test 用 1，连续评测用 N）")
    p.add_argument("--seed", type=int, default=None,
                   help="随机种子；第 ep 个 episode 使用 seed+ep-1（None=每次随机）")
    p.add_argument("--gui", action="store_true",
                   help="使用 sumo-gui 图形界面（默认关闭；SSH 无显示环境下不可用）")
    p.add_argument("--output-dir", default=os.path.join(
        BASE_DIR, "logs", "demo_" + time.strftime("%Y%m%d-%H%M%S")),
        help="日志与指标输出目录（默认 edge_deploy/logs/demo_<时间戳>）")
    p.add_argument("--checkpoint", default=DEFAULT_CHECKPOINT,
                   help="checkpoint 目录（默认固定 V1 step600）")
    return p.parse_args()


def classify_error(e):
    """把运行期异常映射到部署错误分类（SUMO / TraCI / Ray-RLlib / PyTorch / 其他）。"""
    mod = type(e).__module__ or ""
    msg = str(e)
    if mod.startswith("traci") or "TraCI" in msg or "traci" in msg.lower():
        return "TraCI"
    if "sumo" in mod.lower() or "SUMO" in msg or "sumo" in msg.lower():
        return "SUMO"
    if mod.startswith("torch"):
        return "PyTorch"
    if mod.startswith("ray"):
        return "Ray/RLlib"
    return "运行时"


def read_last_env_row(csv_path):
    """读取环境自写的 env_metrics.csv 最后一行的 dict（列名→值）。"""
    if not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0:
        return None
    try:
        with open(csv_path, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        return rows[-1] if rows else None
    except Exception:
        return None


def fmt(x, digits=4):
    if x is None:
        return "N/A"
    if isinstance(x, (int, float)):
        return "%.*f" % (digits, x)
    return str(x)


def rss_mb():
    """进程常驻内存（MB）：优先 psutil，回退 /proc/self/status（Linux）。"""
    try:
        import psutil
        return psutil.Process(os.getpid()).memory_info().rss / 1048576.0
    except Exception:
        pass
    try:
        with open("/proc/self/status", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return float(line.split()[1]) / 1024.0
    except Exception:
        pass
    return None


def main():
    args = parse_args()

    # ---- checkpoint 存在性检查（分类为 checkpoint / 路径）----
    if not os.path.isdir(args.checkpoint):
        die("checkpoint", "checkpoint 目录不存在：%s（可用 --checkpoint 指定其他路径）" % args.checkpoint)
    if not os.path.isfile(os.path.join(args.checkpoint, "algorithm_state.pkl")):
        die("checkpoint", "checkpoint 缺少 algorithm_state.pkl，不是本运行时支持的旧格式：%s" % args.checkpoint)

    os.makedirs(args.output_dir, exist_ok=True)
    log_path = os.path.join(args.output_dir, "demo_runtime.log")
    env_csv = os.path.join(args.output_dir, "env_metrics.csv")      # 环境自写的每 episode 指标
    ep_csv = os.path.join(args.output_dir, "episode_metrics.csv")   # 本运行时汇总（含耗时/推理耗时）

    def log(msg):
        line = "%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
        print(line, flush=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    log("=== edge demo runtime 启动 ===")
    log("checkpoint=%s" % args.checkpoint)
    log("episodes=%s seed=%s gui=%s" % (args.episodes, args.seed, args.gui))
    log("output_dir=%s" % args.output_dir)
    log("python=%s" % sys.version.split()[0])
    try:
        log("torch=%s cuda=%s cpu_cores=%s" % (torch.__version__, torch.cuda.is_available(),
                                               os.cpu_count() or "?"))
    except Exception:
        pass

    # ---- Ray 初始化（单进程、CPU-only；不启动 rollout worker）----
    try:
        ray.init(ignore_reinit_error=True)
        log("ray=%s 初始化完成（local 单进程，num_gpus=0）" % ray.__version__)
    except Exception as e:
        die("Ray/RLlib", "ray.init() 失败：%s" % e, log_path)

    env = None
    runner = None
    try:
        t_env = time.perf_counter()
        env = SignalPlatoonEnv(scenario="signal_platoon",
                               net_file=NET_FILE,
                               route_file=ROUTE_FILE,
                               add_file=ADD_FILE,
                               cfg_file=CFG_FILE,
                               output_dir=env_csv,
                               pre_training=False,
                               use_gui=args.gui,
                               direct_start=True,
                               central_critic=False)
        log("SignalPlatoonEnv 构建完成（%.1fs）：信号灯=%d 个（%s），platoon 车位=%d"
            % (time.perf_counter() - t_env, len(env.signal_agent_ids),
               sorted(env.signal_agent_ids), env.PA_num))
    except Exception as e:
        die("SUMO环境", "构建 SignalPlatoonEnv 失败（%s: %s）。请确认 SUMO 已安装且路网文件完整。"
            % (type(e).__name__, e), log_path)

    policy_set, policy_map, _ = env.get_policy_dict()
    policy_map_fn = lambda agent_id, *a, **k: (
        "platoon" if str(agent_id).startswith("platoon") else policy_map[agent_id])
    log("策略集合（%d 个）：%s" % (len(policy_set), sorted(policy_set)))

    # ---- checkpoint 加载（复用 eval_utils.CheckpointPolicyRunner）----
    try:
        t_ckpt = time.perf_counter()
        runner = CheckpointPolicyRunner(args.checkpoint, policy_set, policy_map_fn,
                                        env, explore=False)
        log("checkpoint 加载成功（%.1fs）；explore=False；num_rollout_workers=0（无 rollout worker）"
            % (time.perf_counter() - t_ckpt))
    except Exception as e:
        die("checkpoint", "CheckpointPolicyRunner 加载失败（%s: %s）。若异常来自 Ray/RLlib 内部，"
            "请同时检查 ray 版本是否落在 [2.10, 2.40)；若来自权重形状不匹配，请确认 checkpoint 为 "
            "V1+Cat（joint_sync_v1_seed0_20260722-105557/step600）。" % (type(e).__name__, e), log_path)

    # ---- 每 episode 指标汇总 CSV（本运行时写入）----
    ep_header = ["episode", "steps", "wall_time_s", "mean_agent_inference_ms", "mean_step_time_ms",
                 "avg_speed", "avg_wait_time", "avg_travel_time", "avg_fuel_consumption",
                 "throughput_output", "vehicle_num"]
    _header_written = not os.path.exists(ep_csv) or os.path.getsize(ep_csv) == 0

    step_total_sums = []   # 每个控制步所有 agent 推理耗时之和（秒）
    agent_inf_ms = []      # 单个 agent 推理耗时（毫秒）
    ep_walls = []

    try:
        for ep in range(1, args.episodes + 1):
            ep_seed = None if args.seed is None else args.seed + ep - 1
            seed_msg = "seed=%d" % ep_seed if ep_seed is not None else "random"
            log("---- episode %d/%d (%s) ----" % (ep, args.episodes, seed_msg))
            t0 = time.perf_counter()

            try:
                obs, _ = env.reset(seed=ep_seed)
                log("SUMO %s 成功（traci 已连接）" % ("首次启动" if env.temp == 1 and ep == 1 else "重载"))
            except Exception as e:
                die("TraCI", "episode %d env.reset（SUMO 启动/重载）失败（%s: %s）。"
                    "请确认 sumo 可执行文件可用（见 README 中 SUMO_HOME 设置）。"
                    % (ep, type(e).__name__, e), log_path)

            steps = 0
            done = False
            step_times_ms = []
            while not done:
                try:
                    ts = time.perf_counter()
                    actions = {}
                    for aid, o in obs.items():
                        ta = time.perf_counter()
                        actions[aid] = runner.compute_action(aid, o)
                        agent_inf_ms.append((time.perf_counter() - ta) * 1000.0)
                    obs, _, terminateds, _, _ = env.step(actions)
                    step_times_ms.append((time.perf_counter() - ts) * 1000.0)
                    steps += 1
                    done = bool(terminateds.get("__all__", False))
                except Exception as e:
                    cat = classify_error(e)
                    die(cat, "episode %d 第 %d 步失败（%s: %s）。TraCI 断连或 SUMO 崩溃请检查日志。"
                        % (ep, steps + 1, type(e).__name__, e), log_path)

            wall = time.perf_counter() - t0
            ep_walls.append(wall)
            step_total_sums.extend(step_times_ms)

            row = read_last_env_row(env_csv)
            if row is None:
                log("WARNING: 未读到 env_metrics.csv 指标行（episode %d）" % ep)
                m = {"avg_speed": None, "avg_wait_time": None, "ave_travel_time": None,
                     "avg_fuel_consumption": None, "output": None, "vehicle_num": None}
            else:
                m = row

            mean_agent_ms = sum(agent_inf_ms) / len(agent_inf_ms) if agent_inf_ms else 0.0
            mean_step_ms = sum(step_times_ms) / len(step_times_ms) if step_times_ms else 0.0
            log("episode %d 完成：steps=%d 耗时=%.1fs 单agent推理均值=%.2fms 单控制步均值=%.2fms" %
                (ep, steps, wall, mean_agent_ms, mean_step_ms))
            log("  指标：平均速度=%s m/s | 平均等待时间=%s s | 平均旅行时间=%s s | "
                "平均油耗=%s L | 通行量(驶离)=%s 辆 | 进入路网=%s 辆"
                % (fmt(m.get("avg_speed")), fmt(m.get("avg_wait_time")),
                   fmt(m.get("ave_travel_time")), fmt(m.get("avg_fuel_consumption")),
                   fmt(m.get("output")), fmt(m.get("vehicle_num"))))

            with open(ep_csv, "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if _header_written:
                    w.writerow(ep_header)
                    _header_written = False
                w.writerow([ep, steps, "%.2f" % wall, "%.2f" % mean_agent_ms, "%.2f" % mean_step_ms,
                            fmt(m.get("avg_speed")), fmt(m.get("avg_wait_time")),
                            fmt(m.get("ave_travel_time")), fmt(m.get("avg_fuel_consumption")),
                            fmt(m.get("output")), fmt(m.get("vehicle_num"))])

        # ---- 汇总 ----
        n_ep = len(ep_walls)
        n_steps = len(step_total_sums)
        log("=== 汇总（%d episodes）===" % n_ep)
        if n_ep:
            log("完整 episode 平均耗时=%.1fs（累计=%.1fs）" % (sum(ep_walls) / n_ep, sum(ep_walls)))
        if agent_inf_ms:
            log("单步推理：%d 次 agent 推理，均值=%.2fms，p50=%.2fms，p95=%.2fms，最大=%.2fms"
                % (len(agent_inf_ms), sum(agent_inf_ms) / len(agent_inf_ms),
                   sorted(agent_inf_ms)[int(len(agent_inf_ms) * 0.5)],
                   sorted(agent_inf_ms)[int(len(agent_inf_ms) * 0.95)],
                   max(agent_inf_ms)))
        if step_total_sums:
            log("单控制步（6 信号 + 活跃车队）推理合计均值=%.2fms" %
                (sum(step_total_sums) / len(step_total_sums)))
        rss = rss_mb()
        log("进程常驻内存=%.0f MB" % rss if rss else "进程常驻内存=N/A")
        log("=== edge demo runtime 正常结束 ===")
    except SystemExit:
        raise
    except Exception as e:
        cat = classify_error(e)
        die(cat, "运行期异常（%s: %s）" % (type(e).__name__, e), log_path)
    finally:
        try:
            if runner is not None:
                runner.stop()
        except Exception:
            pass
        try:
            if env is not None:
                env.close()
        except Exception:
            pass
        try:
            ray.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    main()
