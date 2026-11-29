"""EdgeTrafficSim App 2 — Headless A/B Policy & Sensitivity Matrix CLI Runner."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from skeleton.config import load_portal_config
from skeleton.demo_engine import run_sandbox_simulation
from skeleton.sim_contract import (
    SIM_INCIDENT_NODES,
    SIM_PROFILE_META,
    build_ab_comparison,
    parse_sim_run_summary,
    validate_sim_params,
)

APP2_DIR = Path(__file__).resolve().parent
if str(APP2_DIR) not in sys.path:
    sys.path.insert(0, str(APP2_DIR))

from report import render_html_scorecard  # noqa: E402


DEFAULT_MATRIX_ARMS = [
    {
        "arm": "fixed_baseline",
        "signal_policy": "fixed_time",
        "routing_mode": "static_route",
        "rl_objective": "balanced",
    },
    {
        "arm": "max_pressure_static",
        "signal_policy": "max_pressure",
        "routing_mode": "static_route",
        "rl_objective": "balanced",
    },
    {
        "arm": "rl_heterognn_dynamic",
        "signal_policy": "rl_heterognn",
        "routing_mode": "rl_dynamic",
        "rl_objective": "max_efficiency",
    },
]


def run_benchmark_matrix(
    output_root: Path,
    profiles: List[str],
    incident_node: str,
    seed: int,
    episodes: int = 1,
    fps: int = 10,
    demo_seed_dir: Path | None = None,
) -> Dict[str, Any]:
    """Execute a reproducible multi-policy A/B sweep and emit JSON/CSV/HTML reports."""
    output_root.mkdir(parents=True, exist_ok=True)
    rows: List[Dict[str, Any]] = []
    comparisons: List[Dict[str, Any]] = []

    for profile in profiles:
        arm_runs: Dict[str, tuple[str, Dict[str, Any]]] = {}
        for arm_spec in DEFAULT_MATRIX_ARMS:
            err = validate_sim_params(
                profile=profile,
                signal_policy=arm_spec["signal_policy"],
                routing_mode=arm_spec["routing_mode"],
                rl_objective=arm_spec["rl_objective"],
                incident_node=incident_node,
                episodes=episodes,
                seed=seed,
                fps=fps,
            )
            if err:
                raise ValueError(err)

            run_id = f"{profile}_{arm_spec['arm']}_s{seed}"
            run_dir = output_root / "runs" / run_id
            run_sandbox_simulation(
                output_dir=run_dir,
                profile=profile,
                signal_policy=arm_spec["signal_policy"],
                routing_mode=arm_spec["routing_mode"],
                rl_objective=arm_spec["rl_objective"],
                incident_node=incident_node,
                episodes=episodes,
                seed=seed,
                fps=fps,
                demo_seed_dir=demo_seed_dir,
                step_delay_s=0.0,
            )
            sm = parse_sim_run_summary(run_dir, lang="en")
            arm_runs[arm_spec["arm"]] = (run_id, sm)
            rows.append({
                "run_id": run_id,
                "arm": arm_spec["arm"],
                "profile": profile,
                "incident_node": incident_node,
                "signal_policy": arm_spec["signal_policy"],
                "routing_mode": arm_spec["routing_mode"],
                "rl_objective": arm_spec["rl_objective"],
                "throughput_veh": sm["throughput_veh"],
                "travel_time_s": sm["travel_time_s"],
                "wait_time_s": sm["wait_time_s"],
                "speed_mps": sm["speed_mps"],
                "fuel_consumption_g": sm["fuel_consumption_g"],
                "rerouted_total": sm["rerouted_total"],
                "path_predictability_pct": sm["path_predictability_pct"],
            })

        base_id, base_sm = arm_runs["fixed_baseline"]
        rl_id, rl_sm = arm_runs["rl_heterognn_dynamic"]
        ab = build_ab_comparison(rl_id, rl_sm, base_id, base_sm, lang="en")
        if ab:
            comparisons.append(ab)

    summary_payload = {
        "profiles": profiles,
        "incident_node": incident_node,
        "seed": seed,
        "results": rows,
        "ab_comparisons": comparisons,
    }
    (output_root / "ab_matrix.json").write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")

    csv_path = output_root / "ab_matrix.csv"
    if rows:
        with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    html_path = output_root / "ab_scorecard.html"
    html_path.write_text(render_html_scorecard(summary_payload), encoding="utf-8")
    return summary_payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="edgetrafficsim-ab",
        description="EdgeTrafficSim App 2: Headless A/B Policy & Sensitivity Matrix Runner",
    )
    parser.add_argument(
        "--profiles",
        default="baseline,demand_1.2",
        help="Comma-separated scenario profiles (e.g. baseline,demand_1.2,cav_0.4)",
    )
    parser.add_argument(
        "--incident",
        default="nt2",
        choices=list(SIM_INCIDENT_NODES),
        help="Target junction bottleneck injection (default: nt2)",
    )
    parser.add_argument("--seed", type=int, default=1000, help="Deterministic random seed")
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output directory for JSON, CSV, and HTML scorecard",
    )
    args = parser.parse_args(argv)

    cfg = load_portal_config(root_dir=ROOT_DIR, demo_override=True)
    profiles = [p.strip() for p in args.profiles.split(",") if p.strip()]
    for p in profiles:
        if p not in SIM_PROFILE_META:
            parser.error(f"Unknown profile '{p}'. Valid: {', '.join(SIM_PROFILE_META)}")

    out_dir = Path(args.output_dir).resolve() if args.output_dir else (cfg.data_dir / "ab_reports")
    payload = run_benchmark_matrix(
        output_root=out_dir,
        profiles=profiles,
        incident_node=args.incident,
        seed=args.seed,
        demo_seed_dir=cfg.demo_seed_dir,
    )
    print(f"[EdgeTrafficSim AB-CLI] Completed {len(payload['results'])} runs -> {out_dir}")
    for comp in payload["ab_comparisons"]:
        print(
            f"  A/B Gain ({comp['current_run_id']} vs {comp['baseline_run_id']}): "
            f"throughput {comp['throughput_delta']:+d} ({comp['throughput_pct']:+.1f}%), "
            f"wait {comp['wait_time_delta']:+.2f}s ({comp['wait_time_pct']:+.1f}%), "
            f"rerouted={comp['rerouted_cur']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
