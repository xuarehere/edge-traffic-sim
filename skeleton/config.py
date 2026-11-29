"""Layered configuration and recursive secret redaction for EdgeTrafficSim."""

from __future__ import annotations

import copy
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SECRET_KEYS = frozenset({
    "password",
    "pass",
    "passwd",
    "token",
    "secret",
    "api_key",
    "apikey",
    "private_key",
    "ssh_pass",
    "auth_secret_token",
    "admin_password",
})


def _is_secret_key(key: str) -> bool:
    low = str(key).lower()
    if low in SECRET_KEYS:
        return True
    return low.endswith(("_password", "_passwd", "_token", "_secret", "_api_key", "_private_key"))


def redact_secrets(obj: Any) -> Any:
    """Recursively scrub sensitive keys while preserving None and non-secret values."""
    if isinstance(obj, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in obj.items():
            if _is_secret_key(str(k)):
                cleaned[k] = None if v is None else "******"
            else:
                cleaned[k] = redact_secrets(v)
        return cleaned
    if isinstance(obj, list):
        return [redact_secrets(item) for item in obj]
    return obj


def load_json_with_local_override(base_path: Path) -> Dict[str, Any]:
    """Load a JSON config file and merge a gitignored *.local.json override if present."""
    data: Dict[str, Any] = {}
    if base_path.is_file():
        try:
            loaded = json.loads(base_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data.update(loaded)
        except (OSError, json.JSONDecodeError):
            pass

    local_path = base_path.with_name(f"{base_path.stem}.local{base_path.suffix}")
    if local_path.is_file():
        try:
            override = json.loads(local_path.read_text(encoding="utf-8"))
            if isinstance(override, dict):
                data.update(override)
        except (OSError, json.JSONDecodeError):
            pass
    return data


@dataclass
class PortalConfig:
    """Runtime configuration resolved from defaults, *.local.json, and env vars."""

    host: str = "127.0.0.1"
    port: int = 8000
    node_label: str = "192.0.2.10"
    admin_username: str = "admin"
    admin_password: str = "admin123"  # pragma: allowlist secret
    cookie_name: str = "edgetrafficsim_token"
    auth_secret_token: str = "edgetrafficsim_session_v1"  # pragma: allowlist secret
    demo_mode: bool = False
    sim_mode: str = "auto"  # "auto" | "demo" | "docker"
    default_lang: str = "en"
    root_dir: Path = field(default_factory=lambda: PROJECT_ROOT)
    data_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data")
    sumo_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "sumo-edge-simulation")

    @property
    def runs_dir(self) -> Path:
        if self.demo_mode or self.data_dir != self.root_dir / "data":
            return self.data_dir / "web_runs"
        return self.sumo_dir / "output" / "web_runs"

    @property
    def demo_seed_dir(self) -> Path:
        return self.sumo_dir / "demo_data"

    def to_public_dict(self) -> Dict[str, Any]:
        """Return a redacted dictionary safe for API inspection and MCP output."""
        raw = {
            "host": self.host,
            "port": self.port,
            "node_label": self.node_label,
            "admin_username": self.admin_username,
            "admin_password": self.admin_password,
            "cookie_name": self.cookie_name,
            "auth_secret_token": self.auth_secret_token,
            "demo_mode": self.demo_mode,
            "sim_mode": self.sim_mode,
            "default_lang": self.default_lang,
            "runs_dir": str(self.runs_dir),
        }
        return redact_secrets(raw)


def load_portal_config(
    root_dir: Path | None = None,
    demo_override: bool | None = None,
) -> PortalConfig:
    """Build PortalConfig from settings.json (+ *.local.json) and environment variables."""
    root = (root_dir or PROJECT_ROOT).resolve()
    merged = load_json_with_local_override(root / "settings.json")

    env_demo = os.environ.get("EDGETRAFFICSIM_DEMO", "").strip().lower()
    demo_mode = (
        demo_override
        if demo_override is not None
        else (env_demo in {"1", "true", "yes"} or bool(merged.get("demo_mode", False)))
    )

    env_data_dir = os.environ.get("EDGETRAFFICSIM_DATA_DIR", "").strip()
    data_dir = Path(env_data_dir).resolve() if env_data_dir else (root / "data")

    sim_mode = os.environ.get("EDGETRAFFICSIM_SIM_MODE", str(merged.get("sim_mode", "auto"))).strip().lower()
    if demo_mode:
        sim_mode = "demo"

    host = os.environ.get("EDGETRAFFICSIM_HOST", str(merged.get("host", "127.0.0.1")))
    port_raw = os.environ.get("EDGETRAFFICSIM_PORT", str(merged.get("port", 8000)))
    try:
        port = int(port_raw)
    except ValueError:
        port = 8000

    return PortalConfig(
        host=host,
        port=port,
        node_label=str(merged.get("node_label", "192.0.2.10")),
        admin_username=os.environ.get(
            "EDGETRAFFICSIM_ADMIN_USER", str(merged.get("admin_username", "admin"))
        ),
        admin_password=os.environ.get(
            "EDGETRAFFICSIM_ADMIN_PASS", str(merged.get("admin_password", "admin123"))
        ),
        cookie_name=str(merged.get("cookie_name", "edgetrafficsim_token")),
        auth_secret_token=os.environ.get(
            "EDGETRAFFICSIM_AUTH_TOKEN",
            str(merged.get("auth_secret_token", "edgetrafficsim_session_v1")),
        ),
        demo_mode=demo_mode,
        sim_mode=sim_mode,
        default_lang=str(merged.get("default_lang", "en")),
        root_dir=root,
        data_dir=data_dir,
        sumo_dir=root / "sumo-edge-simulation",
    )
