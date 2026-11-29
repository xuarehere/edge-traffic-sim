"""Launcher CLI for EdgeTrafficSim App 1 (Traffic Simulation Web Control Portal)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import uvicorn

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from skeleton.config import load_portal_config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="edgetrafficsim-portal",
        description="EdgeTrafficSim Web Control Portal (Login + Overview + Traffic Micro-Simulation)",
    )
    parser.add_argument("--host", default=None, help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="HTTP port (default: 8000)")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run in cross-platform zero-Docker sandbox mode with quick sign-in",
    )
    args = parser.parse_args(argv)

    cfg = load_portal_config(root_dir=ROOT_DIR, demo_override=True if args.demo else None)
    host = args.host or cfg.host
    port = args.port or cfg.port

    from apps.traffic_sim_portal_loader import build_portal_app  # noqa: E402
    app = build_portal_app(cfg)
    uvicorn.run(app, host=host, port=port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
