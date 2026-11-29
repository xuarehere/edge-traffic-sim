"""Shared simulation contracts, validators, telemetry parsers, and A/B diff builder."""

from __future__ import annotations

import csv
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SIM_PROFILE_META: Dict[str, Dict[str, Any]] = {
    "baseline": {"label_en": "Standard Full CAV (Baseline)", "label_zh": "标准满网联协同 (Baseline)", "cav": 1.0, "demand": 1.0},
    "cav_0.0": {"label_en": "CAV 0% (All Human-Driven)", "label_zh": "CAV 0% (全人工对照)", "cav": 0.0, "demand": 1.0},
    "cav_0.2": {"label_en": "CAV 20% (Low Mixed Flow)", "label_zh": "CAV 20% (低网联混合)", "cav": 0.2, "demand": 1.0},
    "cav_0.4": {"label_en": "CAV 40% (Platoon Phase Shift)", "label_zh": "CAV 40% (编队相变临界)", "cav": 0.4, "demand": 1.0},
    "cav_0.6": {"label_en": "CAV 60% (Moderate Connected)", "label_zh": "CAV 60% (中度网联流)", "cav": 0.6, "demand": 1.0},
    "cav_0.8": {"label_en": "CAV 80% (High Cooperative)", "label_zh": "CAV 80% (高网联协同)", "cav": 0.8, "demand": 1.0},
    "cav_1.0": {"label_en": "CAV 100% (Full Autonomous)", "label_zh": "CAV 100% (全自主编队)", "cav": 1.0, "demand": 1.0},
    "demand_0.2": {"label_en": "Demand 0.2x (Off-Peak Night)", "label_zh": "需求 0.2x (夜间低峰)", "cav": 1.0, "demand": 0.2},
    "demand_0.4": {"label_en": "Demand 0.4x (Light Flow)", "label_zh": "需求 0.4x (低峰平稳)", "cav": 1.0, "demand": 0.4},
    "demand_0.6": {"label_en": "Demand 0.6x (Daytime Normal)", "label_zh": "需求 0.6x (日间平峰)", "cav": 1.0, "demand": 0.6},
    "demand_0.8": {"label_en": "Demand 0.8x (Shoulder Peak)", "label_zh": "需求 0.8x (次高峰负荷)", "cav": 1.0, "demand": 0.8},
    "demand_1.0": {"label_en": "Demand 1.0x (Nominal Capacity)", "label_zh": "需求 1.0x (基准饱和)", "cav": 1.0, "demand": 1.0},
    "demand_1.2": {"label_en": "Demand 1.2x (Peak Mild Oversat.)", "label_zh": "需求 1.2x (高峰轻度拥堵)", "cav": 1.0, "demand": 1.2},
    "demand_1.4": {"label_en": "Demand 1.4x (Extreme Overload)", "label_zh": "需求 1.4x (超饱和过载)", "cav": 1.0, "demand": 1.4},
}

SIM_SIGNAL_POLICY_META: Dict[str, Dict[str, str]] = {
    "rl_heterognn": {"label_en": "HeteroGNN-MARL Adaptive Signal", "label_zh": "强化学习自主配时 (HeteroGNN-MARL)", "short_en": "RL Signal", "short_zh": "RL自主配时"},
    "max_pressure": {"label_en": "Max-Pressure Heuristic Control", "label_zh": "最大压力启发式信控 (Max-Pressure)", "short_en": "Max-Pressure", "short_zh": "最大压力"},
    "fixed_time": {"label_en": "Fixed-Time 35s Baseline", "label_zh": "传统定周期信控对照 (Fixed-Time 35s)", "short_en": "Fixed-Time", "short_zh": "定周期对照"},
}

SIM_ROUTING_MODE_META: Dict[str, Dict[str, str]] = {
    "rl_dynamic": {"label_en": "Spatio-Temporal Dynamic Rerouting", "label_zh": "时空感知自主路径规划 (Dynamic)", "short_en": "Dynamic Route", "short_zh": "动态绕行"},
    "static_route": {"label_en": "Static Shortest-Path Baseline", "label_zh": "传统静态最短路径 (Static)", "short_en": "Static Route", "short_zh": "静态路径"},
}

SIM_RL_OBJECTIVE_META: Dict[str, Dict[str, str]] = {
    "max_efficiency": {"label_en": "Max Throughput & Efficiency", "label_zh": "最大通行效率优先 (Efficiency)", "short_en": "Max Efficiency", "short_zh": "效率优先"},
    "balanced": {"label_en": "Efficiency-Energy Balanced", "label_zh": "效率-能耗均衡 (Balanced)", "short_en": "Balanced", "short_zh": "综合均衡"},
    "eco_platoon": {"label_en": "Eco-Platoon Low Carbon", "label_zh": "绿色编队低碳优先 (Eco-Platoon)", "short_en": "Eco-Platoon", "short_zh": "低碳编队"},
}

SIM_INCIDENT_NODES: Tuple[str, ...] = ("none", "nt1", "nt2", "nt3", "nt4", "nt5", "nt6")


def validate_sim_params(
    profile: str,
    signal_policy: str,
    routing_mode: str,
    rl_objective: str,
    incident_node: str,
    episodes: int,
    seed: int,
    fps: int,
) -> Optional[str]:
    """Return an error string if any simulation parameter is outside the safe allowlist."""
    if profile not in SIM_PROFILE_META:
        return f"Unsupported simulation profile: {profile}"
    if signal_policy not in SIM_SIGNAL_POLICY_META:
        return f"Unsupported signal policy: {signal_policy}"
    if routing_mode not in SIM_ROUTING_MODE_META:
        return f"Unsupported routing mode: {routing_mode}"
    if rl_objective not in SIM_RL_OBJECTIVE_META:
        return f"Unsupported RL objective: {rl_objective}"
    if incident_node not in SIM_INCIDENT_NODES:
        return f"Unsupported incident node: {incident_node}"
    if not (1 <= episodes <= 4):
        return f"episodes must be between 1 and 4, got {episodes}"
    if not (0 <= seed <= 2147483647):
        return f"seed must be between 0 and 2147483647, got {seed}"
    if not (5 <= fps <= 15):
        return f"fps must be between 5 and 15, got {fps}"
    return None


def safe_run_dir(runs_root: Path, run_id: str) -> Path:
    """Resolve run_id strictly inside runs_root, preventing path traversal."""
    if not run_id or "/" in run_id or "\\" in run_id or ".." in run_id or run_id.startswith("."):
        raise ValueError(f"Invalid simulation run_id: {run_id}")
    root_resolved = runs_root.resolve()
    target = (root_resolved / run_id).resolve()
    try:
        target.relative_to(root_resolved)
    except ValueError as exc:
        raise PermissionError(f"Path escapes runs root: {run_id}") from exc
    return target


def _avg_col(rows: List[Dict[str, str]], col: str, default: float = 0.0) -> float:
    vals: List[float] = []
    for r in rows:
        try:
            if r.get(col) not in (None, ""):
                vals.append(float(r[col]))
        except (TypeError, ValueError):
            continue
    return (sum(vals) / len(vals)) if vals else default


def _lang_key(lang: str) -> str:
    return "zh" if str(lang).lower().startswith("zh") else "en"


def parse_sim_run_summary(run_dir: Path, lang: str = "en") -> Dict[str, Any]:
    """Parse env_metrics.csv, episode_metrics.csv, decision_config.json, and decision_events.json."""
    lk = _lang_key(lang)
    env_csv = run_dir / "env_metrics.csv"
    ep_csv = run_dir / "episode_metrics.csv"
    cfg_json = run_dir / "decision_config.json"
    ev_json = run_dir / "decision_events.json"

    env_rows: List[Dict[str, str]] = []
    ep_rows: List[Dict[str, str]] = []
    cfg_data: Dict[str, Any] = {}
    ev_summary: Dict[str, Any] = {}

    if env_csv.is_file():
        try:
            with env_csv.open("r", encoding="utf-8") as f:
                env_rows = list(csv.DictReader(f))
        except OSError:
            pass
    if ep_csv.is_file():
        try:
            with ep_csv.open("r", encoding="utf-8") as f:
                ep_rows = list(csv.DictReader(f))
        except OSError:
            pass
    if cfg_json.is_file():
        try:
            cfg_data = json.loads(cfg_json.read_text(encoding="utf-8")) or {}
        except (OSError, json.JSONDecodeError):
            pass
    if ev_json.is_file():
        try:
            ev_summary = (json.loads(ev_json.read_text(encoding="utf-8")) or {}).get("summary", {})
        except (OSError, json.JSONDecodeError):
            pass

    profile = cfg_data.get("profile") or (ep_rows[-1].get("profile", "baseline") if ep_rows else "baseline")
    p_meta = SIM_PROFILE_META.get(profile, {"label_en": profile, "label_zh": profile, "cav": 1.0, "demand": 1.0})
    cav_rate = _avg_col(ep_rows, "cav_penetration_rate", float(cfg_data.get("cav_penetration_rate", p_meta["cav"])))
    demand_mult = _avg_col(ep_rows, "traffic_demand_multiplier", float(cfg_data.get("traffic_demand_multiplier", p_meta["demand"])))

    signal_policy = cfg_data.get("signal_policy") or (ep_rows[-1].get("signal_policy") if ep_rows else None) or "rl_heterognn"
    routing_mode = cfg_data.get("routing_mode") or (ep_rows[-1].get("routing_mode") if ep_rows else None) or "static_route"
    rl_objective = cfg_data.get("rl_objective") or (ep_rows[-1].get("rl_objective") if ep_rows else None) or "balanced"
    incident_node = cfg_data.get("incident_node") or (ep_rows[-1].get("incident_node") if ep_rows else None) or "none"

    sp_meta = SIM_SIGNAL_POLICY_META.get(signal_policy, {"label_en": signal_policy, "label_zh": signal_policy, "short_en": signal_policy, "short_zh": signal_policy})
    rm_meta = SIM_ROUTING_MODE_META.get(routing_mode, {"label_en": routing_mode, "label_zh": routing_mode, "short_en": routing_mode, "short_zh": routing_mode})
    ob_meta = SIM_RL_OBJECTIVE_META.get(rl_objective, {"label_en": rl_objective, "label_zh": rl_objective, "short_en": rl_objective, "short_zh": rl_objective})

    inc_tag = ""
    if incident_node != "none":
        inc_tag = f"·{incident_node}瓶颈" if lk == "zh" else f"·{incident_node} Bottleneck"
    strategy_tag = f"{sp_meta[f'short_{lk}']}+{rm_meta[f'short_{lk}']}{inc_tag}"

    travel_time = round(_avg_col(env_rows, "ave_travel_time", 0.0), 1)
    fuel_g = round(_avg_col(env_rows, "avg_fuel_consumption", 0.0), 1)
    wait_time = round(_avg_col(env_rows, "avg_wait_time", 0.0), 2)
    speed_mps = round(_avg_col(env_rows, "avg_speed", 0.0), 2)
    throughput = int(round(_avg_col(env_rows, "output", 0.0)))
    vehicle_num = int(round(_avg_col(env_rows, "vehicle_num", 0.0)))
    total_dist_m = _avg_col(env_rows, "veh*distance", 0.0)
    energy_eff = round(_avg_col(env_rows, "veh*distance/fuelconsumption", 0.0), 2)
    steps_per_ep = int(round(_avg_col(ep_rows, "steps", 120)))
    video_fps = int(round(_avg_col(ep_rows, "fps", float(cfg_data.get("fps", 10)))))
    video_dur = round(sum(float(r.get("video_duration_s") or 0.0) for r in ep_rows), 1) if ep_rows else 0.0

    return {
        "has_env_metrics": len(env_rows) > 0,
        "has_v3_config": bool(cfg_data),
        "episodes_count": max(len(ep_rows), len(env_rows), 1),
        "profile": profile,
        "profile_label": p_meta[f"label_{lk}"],
        "signal_policy": signal_policy,
        "signal_policy_label": sp_meta[f"label_{lk}"],
        "signal_policy_short": sp_meta[f"short_{lk}"],
        "routing_mode": routing_mode,
        "routing_mode_label": rm_meta[f"label_{lk}"],
        "routing_mode_short": rm_meta[f"short_{lk}"],
        "rl_objective": rl_objective,
        "rl_objective_label": ob_meta[f"label_{lk}"],
        "rl_objective_short": ob_meta[f"short_{lk}"],
        "incident_node": incident_node,
        "strategy_tag": strategy_tag,
        "seed": int(cfg_data.get("seed", 1000)),
        "cav_rate": round(cav_rate, 2),
        "demand_multiplier": round(demand_mult, 2),
        "travel_time_s": travel_time,
        "fuel_consumption_g": fuel_g,
        "wait_time_s": wait_time,
        "speed_mps": speed_mps,
        "speed_kmh": round(speed_mps * 3.6, 1),
        "throughput_veh": throughput,
        "vehicle_num": vehicle_num,
        "total_distance_km": round(total_dist_m / 1000.0, 1),
        "energy_efficiency": energy_eff,
        "steps": steps_per_ep,
        "fps": video_fps,
        "video_duration_s": video_dur,
        "rerouted_total": int(ev_summary.get("rerouted_total", 0)),
        "path_predictability_pct": float(ev_summary["path_predictability_pct"]) if ev_summary.get("path_predictability_pct") is not None else None,
        "signal_switches_total": int(ev_summary.get("signal_switches_total", 0)),
        "avg_rl_signal_reward": float(ev_summary["avg_rl_signal_reward"]) if ev_summary.get("avg_rl_signal_reward") is not None else None,
    }


def load_step_timeline(run_dir: Path) -> Tuple[List[Dict[str, Any]], bool, bool]:
    """Load 121-step TraCI telemetry from step_metrics.csv."""
    step_csv = run_dir / "step_metrics.csv"
    timeline: List[Dict[str, Any]] = []
    has_real_steps = False
    has_v3_telemetry = False
    if step_csv.is_file():
        try:
            with step_csv.open("r", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            total_frames = max(1, len(rows))
            for idx, r in enumerate(rows):
                has_nodes = "nt1_phase" in r and r.get("nt1_phase") not in (None, "")
                if has_nodes:
                    has_v3_telemetry = True
                node_phases = {f"nt{i}": int(float(r.get(f"nt{i}_phase", 0) or 0)) for i in range(1, 7)} if has_nodes else None
                node_queues = {f"nt{i}": int(float(r.get(f"nt{i}_queue", 0) or 0)) for i in range(1, 7)} if has_nodes else None
                timeline.append({
                    "frame_idx": idx,
                    "progress_ratio": round(idx / max(1, total_frames - 1), 4),
                    "episode": int(float(r.get("episode", 1))),
                    "step": int(float(r.get("step", idx))),
                    "sim_time": round(float(r.get("sim_time", 200.0 + idx * 5.0)), 1),
                    "vehicles": int(float(r.get("vehicles", 0))),
                    "speed": round(float(r.get("avg_speed", 0.0)), 2),
                    "wait_time": round(float(r.get("avg_wait_time", 0.0)), 2),
                    "platoon_ratio": round(float(r.get("platoon_ratio", 0.0)), 1),
                    "n_platoon": int(float(r.get("n_platoon", 0))),
                    "n_human": int(float(r.get("n_human", 0))),
                    "rerouted_cum": int(float(r.get("rerouted_cum", 0) or 0)),
                    "path_predictability": round(float(r.get("path_predictability", 0.0) or 0.0), 1),
                    "signal_switches_cum": int(float(r.get("signal_switches_cum", 0) or 0)),
                    "rl_signal_reward": round(float(r.get("rl_signal_reward", 0.0) or 0.0), 2),
                    "node_phases": node_phases,
                    "node_queues": node_queues,
                })
            if timeline:
                has_real_steps = True
        except OSError:
            timeline = []
    return timeline, has_real_steps, has_v3_telemetry


def find_best_baseline_dir(
    runs_root: Path,
    current_dir: Path,
    cur_sm: Dict[str, Any],
    baseline_id: Optional[str] = None,
    lang: str = "en",
) -> Optional[Path]:
    """Select the highest-relevance baseline directory for A/B comparison."""
    if not runs_root.is_dir():
        return None
    if baseline_id:
        cand = safe_run_dir(runs_root, baseline_id)
        return cand if cand.is_dir() and cand != current_dir else None

    candidates: List[Tuple[int, Path]] = []
    for d in sorted(runs_root.iterdir(), key=os.path.getmtime, reverse=True):
        if not d.is_dir() or d == current_dir:
            continue
        sm = parse_sim_run_summary(d, lang=lang)
        if not sm["has_env_metrics"]:
            continue
        score = 0
        if sm["profile"] == cur_sm["profile"]:
            score += 40
        if sm["incident_node"] == cur_sm["incident_node"]:
            score += 35
        if sm["signal_policy"] != cur_sm["signal_policy"]:
            score += 30
        if sm["routing_mode"] != cur_sm["routing_mode"]:
            score += 20
        if sm["signal_policy"] == "fixed_time":
            score += 15
        if sm["has_v3_config"]:
            score += 10
        candidates.append((score, d))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def build_ab_comparison(
    cur_id: str,
    cur_sm: Dict[str, Any],
    base_id: Optional[str],
    base_sm: Optional[Dict[str, Any]],
    lang: str = "en",
) -> Optional[Dict[str, Any]]:
    """Compute exact quantitative deltas and config differences between two simulation runs."""
    if not base_id or not base_sm or not cur_sm.get("has_env_metrics") or not base_sm.get("has_env_metrics"):
        return None

    lk = _lang_key(lang)

    def _pct(new_v: float, old_v: float) -> float:
        if not old_v:
            return 0.0
        return round(((new_v - old_v) / abs(old_v)) * 100.0, 1)

    diffs: List[str] = []
    if cur_sm["signal_policy"] != base_sm["signal_policy"]:
        lbl = "信控" if lk == "zh" else "Signal"
        diffs.append(f"{lbl}: {base_sm['signal_policy_short']} -> {cur_sm['signal_policy_short']}")
    if cur_sm["routing_mode"] != base_sm["routing_mode"]:
        lbl = "路径" if lk == "zh" else "Routing"
        diffs.append(f"{lbl}: {base_sm['routing_mode_short']} -> {cur_sm['routing_mode_short']}")
    if cur_sm["rl_objective"] != base_sm["rl_objective"]:
        lbl = "目标" if lk == "zh" else "Objective"
        diffs.append(f"{lbl}: {base_sm['rl_objective_short']} -> {cur_sm['rl_objective_short']}")
    if cur_sm["incident_node"] != base_sm["incident_node"]:
        none_txt = "无瓶颈" if lk == "zh" else "None"
        b_inc = base_sm["incident_node"] if base_sm["incident_node"] != "none" else none_txt
        c_inc = cur_sm["incident_node"] if cur_sm["incident_node"] != "none" else none_txt
        lbl = "瓶颈" if lk == "zh" else "Bottleneck"
        diffs.append(f"{lbl}: {b_inc} -> {c_inc}")
    if cur_sm["profile"] != base_sm["profile"]:
        lbl = "工况" if lk == "zh" else "Scenario"
        diffs.append(f"{lbl}: {base_sm['profile']} -> {cur_sm['profile']}")

    default_diff = ["同参数不同随机种子复现对照"] if lk == "zh" else ["Seed reproduction comparison"]
    cur_pred = cur_sm.get("path_predictability_pct")
    base_pred = base_sm.get("path_predictability_pct")

    return {
        "current_run_id": cur_id,
        "baseline_run_id": base_id,
        "baseline_tag": f"{base_sm['strategy_tag']} · {base_sm['profile']}",
        "config_diffs": diffs if diffs else default_diff,
        "throughput_cur": cur_sm["throughput_veh"],
        "throughput_base": base_sm["throughput_veh"],
        "throughput_delta": cur_sm["throughput_veh"] - base_sm["throughput_veh"],
        "throughput_pct": _pct(cur_sm["throughput_veh"], base_sm["throughput_veh"]),
        "travel_time_cur": cur_sm["travel_time_s"],
        "travel_time_base": base_sm["travel_time_s"],
        "travel_time_delta": round(cur_sm["travel_time_s"] - base_sm["travel_time_s"], 1),
        "travel_time_pct": _pct(cur_sm["travel_time_s"], base_sm["travel_time_s"]),
        "wait_time_cur": cur_sm["wait_time_s"],
        "wait_time_base": base_sm["wait_time_s"],
        "wait_time_delta": round(cur_sm["wait_time_s"] - base_sm["wait_time_s"], 2),
        "wait_time_pct": _pct(cur_sm["wait_time_s"], base_sm["wait_time_s"]),
        "speed_cur": cur_sm["speed_mps"],
        "speed_base": base_sm["speed_mps"],
        "speed_delta": round(cur_sm["speed_mps"] - base_sm["speed_mps"], 2),
        "speed_pct": _pct(cur_sm["speed_mps"], base_sm["speed_mps"]),
        "fuel_cur": cur_sm["fuel_consumption_g"],
        "fuel_base": base_sm["fuel_consumption_g"],
        "fuel_delta": round(cur_sm["fuel_consumption_g"] - base_sm["fuel_consumption_g"], 1),
        "fuel_pct": _pct(cur_sm["fuel_consumption_g"], base_sm["fuel_consumption_g"]),
        "rerouted_cur": cur_sm.get("rerouted_total", 0),
        "rerouted_base": base_sm.get("rerouted_total", 0),
        "rerouted_delta": cur_sm.get("rerouted_total", 0) - base_sm.get("rerouted_total", 0),
        "predictability_cur": cur_pred,
        "predictability_base": base_pred,
        "predictability_delta": round(cur_pred - base_pred, 1) if (cur_pred is not None and base_pred is not None) else None,
    }


def list_sim_history(runs_root: Path, lang: str = "en", limit: int = 24) -> List[Dict[str, Any]]:
    """Enumerate valid simulation runs sorted by modification time (newest first)."""
    history: List[Dict[str, Any]] = []
    if not runs_root.is_dir():
        return history

    for d in sorted(runs_root.iterdir(), key=os.path.getmtime, reverse=True):
        if not d.is_dir():
            continue
        vid = d / "edge_demo.mp4"
        ep_f = d / "episode_metrics.csv"
        step_f = d / "step_metrics.csv"
        vid_valid = vid.is_file() and vid.stat().st_size > 1024
        has_metrics = ep_f.is_file() and ep_f.stat().st_size > 20
        if not (vid_valid or has_metrics):
            continue

        size_mb = round(vid.stat().st_size / (1024 * 1024), 2) if vid.is_file() else 0.0
        mtime = datetime.fromtimestamp(d.stat().st_mtime).strftime("%m-%d %H:%M")
        sm = parse_sim_run_summary(d, lang=lang)
        history.append({
            "run_id": d.name,
            "created_at": mtime,
            "has_video": vid_valid,
            "video_size_mb": size_mb,
            "profile": sm["profile"],
            "profile_label": sm["profile_label"],
            "signal_policy": sm["signal_policy"],
            "signal_policy_short": sm["signal_policy_short"],
            "routing_mode": sm["routing_mode"],
            "routing_mode_short": sm["routing_mode_short"],
            "rl_objective": sm["rl_objective"],
            "rl_objective_short": sm["rl_objective_short"],
            "incident_node": sm["incident_node"],
            "strategy_tag": sm["strategy_tag"],
            "has_v3_config": sm["has_v3_config"],
            "cav_rate": sm["cav_rate"],
            "demand_multiplier": sm["demand_multiplier"],
            "episodes": sm["episodes_count"],
            "speed_mps": sm["speed_mps"],
            "travel_time_s": sm["travel_time_s"],
            "wait_time_s": sm["wait_time_s"],
            "throughput_veh": sm["throughput_veh"],
            "rerouted_total": sm["rerouted_total"],
            "path_predictability_pct": sm["path_predictability_pct"],
            "has_real_steps": step_f.is_file() and step_f.stat().st_size > 40,
        })
    return history[:limit]
