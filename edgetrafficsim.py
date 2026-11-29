#!/usr/bin/env python3
"""EdgeTrafficSim unified CLI entrypoint for App 1 (Portal) and App 2 (AB Benchmark CLI)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="edgetrafficsim",
        description="EdgeTrafficSim — Skeleton Crew Dual-App Suite (Portal + Headless A/B CLI)",
    )
    sub = parser.add_subparsers(dest="command")

    p_web = sub.add_parser("web", help="Launch App 1: Web Control Portal")
    p_web.add_argument("--host", default=None, help="Bind host (default: 127.0.0.1)")
    p_web.add_argument("--port", type=int, default=8000, help="HTTP port (default: 8000)")
    p_web.add_argument("--demo", action="store_true", help="Enable zero-Docker sandbox mode")

    p_ab = sub.add_parser("ab", help="Launch App 2: Headless A/B Policy & Sensitivity Matrix CLI")
    p_ab.add_argument("--profiles", default="baseline,demand_1.2", help="Comma-separated profiles")
    p_ab.add_argument("--incident", default="nt2", help="Target junction bottleneck (none|nt1..nt6)")
    p_ab.add_argument("--seed", type=int, default=1000, help="Random seed")
    p_ab.add_argument("--output-dir", default=None, help="Output directory")

    p_mcp = sub.add_parser("mcp", help="Run read-only stdio MCP server")

    args = parser.parse_args(argv)
    if args.command in (None, "web"):
        from apps.traffic_sim_portal_loader import build_portal_app
        from skeleton.config import load_portal_config
        import uvicorn

        demo = getattr(args, "demo", False)
        host = getattr(args, "host", None)
        port = getattr(args, "port", 8000)
        cfg = load_portal_config(root_dir=ROOT_DIR, demo_override=True if demo else None)
        app = build_portal_app(cfg)
        uvicorn.run(app, host=host or cfg.host, port=port, log_level="info")
        return 0

    if args.command == "ab":
        import importlib.util

        cli_path = ROOT_DIR / "apps" / "ab-benchmark-cli" / "cli.py"
        spec = importlib.util.spec_from_file_location("ab_benchmark_cli", cli_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        cli_argv = ["--profiles", args.profiles, "--incident", args.incident, "--seed", str(args.seed)]
        if args.output_dir:
            cli_argv.extend(["--output-dir", args.output_dir])
        return mod.main(cli_argv)

    if args.command == "mcp":
        from skeleton.mcp_server import serve_stdio
        serve_stdio()
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
