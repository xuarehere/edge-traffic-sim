"""Helper module avoiding hyphenated directory import issues."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

from skeleton.config import PortalConfig


def build_portal_app(cfg: PortalConfig) -> Any:
    """Dynamically load apps/traffic-sim-portal/server.py and return its FastAPI app."""
    server_path = Path(__file__).resolve().parent / "traffic-sim-portal" / "server.py"
    spec = importlib.util.spec_from_file_location("traffic_sim_portal_server", server_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load portal server at {server_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.create_app(cfg)
