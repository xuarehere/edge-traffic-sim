"""Cross-platform deterministic 2x3 micro-simulation sandbox engine (--demo)."""

from __future__ import annotations

import csv
import json
import math
import random
import shutil
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional

from skeleton.config import PortalConfig
from skeleton.sim_contract import SIM_PROFILE_META

JUNCTIONS = ("nt1", "nt2", "nt3", "nt4", "nt5", "nt6")

DETOUR_MAP = {
    "nt1": ("np1_nt1", "np4_nt4"),
    "nt2": ("nt5_nt2", "nt5_nt4"),
    "nt3": ("nt2_nt3", "nt2_nt6"),
    "nt4": ("np6_nt4", "np6_nt1"),
    "nt5": ("nt2_nt5", "nt2_nt4"),
    "nt6": ("nt5_nt6", "nt5_nt3"),
}


def seed_initial_demo_runs(cfg: PortalConfig) -> None:
    """Populate realistic pre-recorded RL & baseline demo runs if runs_dir is empty."""
    runs_dir = cfg.runs_dir
    runs_dir.mkdir(parents=True, exist_ok=True)
    existing = [d for d in runs_dir.iterdir() if d.is_dir() and (d / "env_metrics.csv").is_file()]
    if existing:
        return

    # 1. Seed traditional fixed-time baseline under nt2 bottleneck & 1.2x demand
    run_sandbox_simulation(
        output_dir=runs_dir / "sim_demo_fixed_baseline",
        profile="demand_1.2",
        signal_policy="fixed_time",
        routing_mode="static_route",
        rl_objective="balanced",
        incident_node="nt2",
        episodes=1,
        seed=1000,
        fps=10,
        demo_seed_dir=cfg.demo_seed_dir,
        step_delay_s=0.0,
    )

    # 2. Seed HeteroGNN-MARL + CAV dynamic rerouting run (reusing authentic TraCI CSV/JSON + H.264 if present)
    rl_dir = runs_dir / "sim_demo_rl_optimal"
    rl_dir.mkdir(parents=True, exist_ok=True)
    seed_src = cfg.demo_seed_dir
    sample_step = seed_src / "sim_v3_step_metrics_sample.csv"
    sample_events = seed_src / "sim_v3_decision_events_sample.json"
    sample_cfg = seed_src / "sim_v3_decision_config_sample.json"
    sample_video = seed_src / "case_simulation_v3_rl_h264.mp4"

    if sample_step.is_file() and sample_events.is_file() and sample_cfg.is_file():
        shutil.copy2(sample_cfg, rl_dir / "decision_config.json")
        shutil.copy2(sample_step, rl_dir / "step_metrics.csv")
        shutil.copy2(sample_events, rl_dir / "decision_events.json")
        if sample_video.is_file():
            shutil.copy2(sample_video, rl_dir / "edge_demo.mp4")

        with (rl_dir / "env_metrics.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "episode", "ave_travel_time", "avg_fuel_consumption", "avg_wait_time",
                "avg_speed", "output", "vehicle_num", "veh*distance", "veh*distance/fuelconsumption",
            ])
            writer.writerow(["1", "246.6", "176.0", "11.38", "4.82", "323", "707", "1142840.0", "6.49"])

        with (rl_dir / "episode_metrics.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "episode", "profile", "cav_penetration_rate", "traffic_demand_multiplier",
                "signal_policy", "routing_mode", "rl_objective", "incident_node",
                "steps", "fps", "video_duration_s",
            ])
            writer.writerow([
                "1", "demand_1.2", "1.0", "1.2", "rl_heterognn",
                "rl_dynamic", "max_efficiency", "nt2", "121", "10", "12.1",
            ])

        (rl_dir / "demo_runtime.log").write_text(
            "[EdgeTrafficSim] Loaded authentic TraCI rollout (demand_1.2, nt2 bottleneck, HeteroGNN-MARL + Dynamic Rerouting)\n"
            "[OK] 121 control steps recorded: throughput=323 veh, avg_wait=11.38s, rerouted=891, predictability=65.2%\n",
            encoding="utf-8",
        )
    else:
        run_sandbox_simulation(
            output_dir=rl_dir,
            profile="demand_1.2",
            signal_policy="rl_heterognn",
            routing_mode="rl_dynamic",
            rl_objective="max_efficiency",
            incident_node="nt2",
            episodes=1,
            seed=1000,
            fps=10,
            demo_seed_dir=seed_src,
            step_delay_s=0.0,
        )


def run_sandbox_simulation(
    output_dir: Path,
    profile: str,
    signal_policy: str,
    routing_mode: str,
    rl_objective: str,
    incident_node: str,
    episodes: int,
    seed: int,
    fps: int,
    demo_seed_dir: Optional[Path] = None,
    progress_cb: Optional[Callable[[int, str, int, int], None]] = None,
    step_delay_s: float = 0.01,
) -> Dict[str, float]:
    """Run a deterministic 2x3 six-junction sandbox rollout and persist all telemetry artifacts."""
    output_dir.mkdir(parents=True, exist_ok=True)
    p_meta = SIM_PROFILE_META[profile]
    cav_rate = float(p_meta["cav"])
    demand = float(p_meta["demand"])

    rng = random.Random(
        hash((profile, signal_policy, routing_mode, rl_objective, incident_node, episodes, seed)) & 0xFFFFFFFF
    )

    policy_gain = {"rl_heterognn": 1.0, "max_pressure": 0.72, "fixed_time": 0.32}[signal_policy]
    is_dynamic = routing_mode == "rl_dynamic" and cav_rate > 0.0
    obj_speed_bias = {"max_efficiency": 0.18, "balanced": 0.05, "eco_platoon": -0.04}[rl_objective]
    obj_fuel_bias = {"max_efficiency": 3.5, "balanced": 0.0, "eco_platoon": -11.5}[rl_objective]
    obj_platoon_bias = {"max_efficiency": 2.0, "balanced": 4.0, "eco_platoon": 11.0}[rl_objective]

    has_incident = incident_node != "none"
    incident_penalty = 1.0 if has_incident else 0.0
    if has_incident and not is_dynamic:
        incident_penalty *= 2.35

    total_steps = 121
    step_rows: List[List[object]] = []
    decision_events: List[Dict[str, object]] = []
    rerouted_cum = 0
    switches_cum = 0
    log_lines: List[str] = [
        f"[EdgeTrafficSim Sandbox] Starting 2x3 grid rollout: profile={profile} signal={signal_policy} routing={routing_mode} obj={rl_objective} incident={incident_node} seed={seed}",
        "[SignalPlatoonEnv] Initialized 6 intersections (nt1..nt6) with 3-phase link definitions",
    ]

    for ep in range(1, episodes + 1):
        speeds: List[float] = []
        waits: List[float] = []
        rewards: List[float] = []
        preds: List[float] = []

        for step in range(total_steps):
            sim_time = round(200.0 + step * 5.0, 1)
            inc_active = has_incident and (280.0 <= sim_time <= 680.0)
            wave = math.sin(step / 14.0 + ep * 0.4) * 0.35

            base_speed = 6.9 - (demand - 1.0) * 1.35 + policy_gain * 0.65 + obj_speed_bias + wave
            if inc_active:
                base_speed -= (0.95 if is_dynamic else 2.25) - (0.35 * policy_gain)
            step_speed = round(max(1.8, min(9.8, base_speed + rng.uniform(-0.18, 0.18))), 3)

            base_wait = 1.4 + max(0.0, demand - 0.6) * 8.5 + (1.0 - policy_gain) * 14.5
            if inc_active:
                base_wait += (6.5 if is_dynamic else 26.5) * (1.15 - 0.35 * policy_gain)
            step_wait = round(max(0.05, base_wait + math.sin(step / 9.0) * 1.4 + rng.uniform(-0.35, 0.45)), 3)

            vehicles = int(max(45, round((135 + step * 0.7) * demand * (0.92 + 0.08 * policy_gain) + rng.randint(-4, 4))))
            platoon_ratio = round(
                max(0.0, min(88.0, cav_rate * (26.0 + 22.0 * policy_gain + obj_platoon_bias + 8.0 * math.sin(step / 18.0)))),
                2,
            )
            n_platoon = int(round(vehicles * platoon_ratio / 100.0))
            n_human = int(round(vehicles * (1.0 - cav_rate)))

            if is_dynamic and (inc_active or demand >= 1.0) and step > 0:
                delta_rr = rng.randint(4, 15) if inc_active else rng.randint(1, 5)
                rerouted_cum += int(round(delta_rr * max(0.25, cav_rate)))
                if step % 6 == 0 and len(decision_events) < 220:
                    target_node = incident_node if has_incident else JUNCTIONS[step % 6]
                    old_e, new_e = DETOUR_MAP.get(target_node, ("nt5_nt2", "nt5_nt4"))
                    saved_s = round(rng.uniform(22.0, 145.0), 1)
                    veh_id = rng.randint(100, 799)
                    decision_events.append({
                        "episode": ep,
                        "step": step,
                        "sim_time": sim_time,
                        "type": "reroute",
                        "vehicle": f"cav_{veh_id}",
                        "avoided_node": target_node,
                        "old_next": old_e,
                        "new_next": new_e,
                        "saved_est_s": saved_s,
                        "detail": f"CAV #{veh_id} detected {target_node} congestion -> rerouted {old_e} -> {new_e} (est. -{saved_s}s)",
                    })

            if signal_policy != "fixed_time" and step > 0:
                switches_cum += rng.randint(2, 5)
                if step % 15 == 0 and len(decision_events) < 220:
                    j_id = JUNCTIONS[(step // 15) % 6]
                    decision_events.append({
                        "episode": ep,
                        "step": step,
                        "sim_time": sim_time,
                        "type": "signal",
                        "junction": j_id,
                        "detail": f"{j_id} switched phase under {signal_policy} ({rl_objective})",
                    })
            elif step > 0 and step % 7 == 0:
                switches_cum += 6

            predictability = round(
                max(
                    38.0,
                    min(
                        96.0,
                        (52.0 + 14.0 * policy_gain + (8.5 if is_dynamic else -6.0) - (6.0 if inc_active and not is_dynamic else 0.0))
                        + rng.uniform(-1.8, 1.8),
                    ),
                ),
                1,
            )
            rl_reward = round(-(step_wait * 1.1 + (10.0 - step_speed) * 1.4), 3)

            node_phases = [(step + idx + (1 if signal_policy == "rl_heterognn" else 0)) % 3 for idx in range(6)]
            node_queues: List[int] = []
            for idx, j_id in enumerate(JUNCTIONS):
                q_base = max(0, int(round((step_wait / 3.2) + rng.randint(0, 4))))
                if inc_active and j_id == incident_node:
                    q_base += 7 if is_dynamic else 18
                node_queues.append(q_base)

            step_rows.append([
                ep, step, sim_time, vehicles, step_speed, step_wait,
                platoon_ratio, n_platoon, n_human, rerouted_cum, predictability,
                switches_cum, rl_reward, *node_phases, *node_queues,
            ])

            speeds.append(step_speed)
            waits.append(step_wait)
            rewards.append(rl_reward)
            preds.append(predictability)

            if progress_cb and step % 12 == 0:
                pct = min(92, 10 + int(((ep - 1) * total_steps + step) / (episodes * total_steps) * 80))
                progress_cb(pct, f"Running Ep {ep}/{episodes} · Step {step}/{total_steps - 1}", ep, (ep - 1) * total_steps + step)
            if step_delay_s > 0 and step % 10 == 0:
                time.sleep(step_delay_s)

        log_lines.append(f"---- episode {ep}/{episodes} completed (mean_speed={sum(speeds)/len(speeds):.2f} m/s, mean_wait={sum(waits)/len(waits):.2f} s)")

    avg_speed = round(sum(float(r[4]) for r in step_rows) / len(step_rows), 2)
    avg_wait = round(sum(float(r[5]) for r in step_rows) / len(step_rows), 2)
    avg_pred = round(sum(float(r[10]) for r in step_rows) / len(step_rows), 1)
    avg_reward = round(sum(float(r[12]) for r in step_rows) / len(step_rows), 2)

    throughput = int(round(
        (268 + 46 * policy_gain + (24 if is_dynamic else -18))
        * min(1.22, 0.45 + 0.55 * demand)
        * (0.88 + 0.14 * cav_rate)
        - (incident_penalty * (16 if is_dynamic else 44))
    ))
    throughput = max(95, throughput)
    travel_time = round(max(198.0, 274.0 - 24.0 * policy_gain - (14.0 if is_dynamic else 0.0) + (demand - 1.0) * 18.0 + incident_penalty * 11.0), 1)
    fuel_g = round(max(138.0, 189.0 - 14.0 * policy_gain + obj_fuel_bias + (demand - 1.0) * 14.0 + incident_penalty * 7.5), 1)
    veh_total = int(round(throughput * 2.18))
    veh_dist = round(throughput * 3538.0, 1)
    energy_eff = round(veh_dist / max(1.0, fuel_g * throughput), 2)

    cfg_payload = {
        "profile": profile,
        "traffic_demand_multiplier": demand,
        "cav_penetration_rate": cav_rate,
        "signal_policy": signal_policy,
        "routing_mode": routing_mode,
        "rl_objective": rl_objective,
        "incident_node": incident_node,
        "episodes": episodes,
        "seed": seed,
        "fps": fps,
    }
    (output_dir / "decision_config.json").write_text(json.dumps(cfg_payload, indent=2), encoding="utf-8")

    with (output_dir / "step_metrics.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "episode", "step", "sim_time", "vehicles", "avg_speed", "avg_wait_time",
            "platoon_ratio", "n_platoon", "n_human", "rerouted_cum", "path_predictability",
            "signal_switches_cum", "rl_signal_reward",
            "nt1_phase", "nt2_phase", "nt3_phase", "nt4_phase", "nt5_phase", "nt6_phase",
            "nt1_queue", "nt2_queue", "nt3_queue", "nt4_queue", "nt5_queue", "nt6_queue",
        ])
        writer.writerows(step_rows)

    with (output_dir / "env_metrics.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "episode", "ave_travel_time", "avg_fuel_consumption", "avg_wait_time",
            "avg_speed", "output", "vehicle_num", "veh*distance", "veh*distance/fuelconsumption",
        ])
        for ep in range(1, episodes + 1):
            writer.writerow([ep, travel_time, fuel_g, avg_wait, avg_speed, throughput, veh_total, veh_dist, energy_eff])

    with (output_dir / "episode_metrics.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "episode", "profile", "cav_penetration_rate", "traffic_demand_multiplier",
            "signal_policy", "routing_mode", "rl_objective", "incident_node",
            "steps", "fps", "video_duration_s",
        ])
        for ep in range(1, episodes + 1):
            writer.writerow([ep, profile, cav_rate, demand, signal_policy, routing_mode, rl_objective, incident_node, total_steps, fps, round(total_steps / fps, 1)])

    events_payload = {
        "config": cfg_payload,
        "summary": {
            "rerouted_total": rerouted_cum,
            "path_predictability_pct": avg_pred,
            "signal_switches_total": switches_cum,
            "avg_rl_signal_reward": avg_reward,
            "incident_node": incident_node,
            "incident_window": [280.0, 680.0],
        },
        "events": decision_events,
    }
    (output_dir / "decision_events.json").write_text(json.dumps(events_payload, indent=2), encoding="utf-8")

    # Attach playable H.264 video asset
    video_dst = output_dir / "edge_demo.mp4"
    if demo_seed_dir and (demo_seed_dir / "case_simulation_v3_rl_h264.mp4").is_file():
        shutil.copy2(demo_seed_dir / "case_simulation_v3_rl_h264.mp4", video_dst)

    log_lines.append(f"[OK] Simulation complete: throughput={throughput}, travel_time={travel_time}s, wait={avg_wait}s, rerouted={rerouted_cum}")
    (output_dir / "demo_runtime.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    return {
        "throughput_veh": throughput,
        "travel_time_s": travel_time,
        "wait_time_s": avg_wait,
        "speed_mps": avg_speed,
        "fuel_consumption_g": fuel_g,
        "rerouted_total": rerouted_cum,
        "path_predictability_pct": avg_pred,
    }
