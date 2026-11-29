"""Pure-stdlib read-only JSON-RPC stdio MCP server for EdgeTrafficSim diagnostics."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from skeleton.config import PortalConfig, load_portal_config
from skeleton.sim_contract import (
    SIM_INCIDENT_NODES,
    SIM_PROFILE_META,
    SIM_RL_OBJECTIVE_META,
    SIM_ROUTING_MODE_META,
    SIM_SIGNAL_POLICY_META,
    build_ab_comparison,
    find_best_baseline_dir,
    list_sim_history,
    parse_sim_run_summary,
    safe_run_dir,
    validate_sim_params,
)
from skeleton.system_probe import get_system_status


class ReadOnlyTrafficMCP:
    """Strictly read-only diagnostic MCP bridge for Kiro & agent workflows."""

    def __init__(self, cfg: PortalConfig | None = None) -> None:
        self.cfg = cfg or load_portal_config(demo_override=True)

    @staticmethod
    def tool_definitions() -> List[Dict[str, Any]]:
        return [
            {
                "name": "get_system_health",
                "description": "Read-only host telemetry, redacted config summary, and simulation backend readiness.",
                "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            },
            {
                "name": "list_simulation_runs",
                "description": "List recent simulation runs and summary KPIs (read-only).",
                "inputSchema": {
                    "type": "object",
                    "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 50}},
                    "additionalProperties": False,
                },
            },
            {
                "name": "inspect_simulation_run",
                "description": "Inspect configuration fingerprint and aggregated KPIs for a single run_id (read-only).",
                "inputSchema": {
                    "type": "object",
                    "properties": {"run_id": {"type": "string"}},
                    "required": ["run_id"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "compare_simulation_runs",
                "description": "Compute quantitative A/B comparison between two simulation runs (read-only).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "current_run_id": {"type": "string"},
                        "baseline_run_id": {"type": "string"},
                    },
                    "required": ["current_run_id"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "validate_simulation_config",
                "description": "Validate simulation parameters against strict allowlists without executing a run.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "profile": {"type": "string"},
                        "signal_policy": {"type": "string"},
                        "routing_mode": {"type": "string"},
                        "rl_objective": {"type": "string"},
                        "incident_node": {"type": "string"},
                        "episodes": {"type": "integer"},
                        "seed": {"type": "integer"},
                        "fps": {"type": "integer"},
                    },
                    "additionalProperties": False,
                },
            },
            {
                "name": "list_skeleton_apps",
                "description": "List the Skeleton Crew core contract and derived applications.",
                "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            },
        ]

    def call_tool(self, name: str, arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
        args = arguments or {}
        if name == "get_system_health":
            return {
                "status": get_system_status(self.cfg),
                "config": self.cfg.to_public_dict(),
            }
        if name == "list_simulation_runs":
            limit = int(args.get("limit", 10))
            return {"runs": list_sim_history(self.cfg.runs_dir, lang="en", limit=max(1, min(50, limit)))}
        if name == "inspect_simulation_run":
            run_id = str(args.get("run_id", ""))
            run_dir = safe_run_dir(self.cfg.runs_dir, run_id)
            if not run_dir.is_dir():
                return {"error": f"Run not found: {run_id}"}
            return {"run_id": run_id, "summary": parse_sim_run_summary(run_dir, lang="en")}
        if name == "compare_simulation_runs":
            cur_id = str(args.get("current_run_id", ""))
            base_id = args.get("baseline_run_id")
            cur_dir = safe_run_dir(self.cfg.runs_dir, cur_id)
            if not cur_dir.is_dir():
                return {"error": f"Current run not found: {cur_id}"}
            cur_sm = parse_sim_run_summary(cur_dir, lang="en")
            base_dir = find_best_baseline_dir(
                self.cfg.runs_dir, cur_dir, cur_sm, str(base_id) if base_id else None, lang="en"
            )
            base_sm = parse_sim_run_summary(base_dir, lang="en") if base_dir else None
            return {
                "comparison": build_ab_comparison(
                    cur_id, cur_sm, base_dir.name if base_dir else None, base_sm, lang="en"
                )
            }
        if name == "validate_simulation_config":
            err = validate_sim_params(
                profile=str(args.get("profile", "baseline")),
                signal_policy=str(args.get("signal_policy", "rl_heterognn")),
                routing_mode=str(args.get("routing_mode", "rl_dynamic")),
                rl_objective=str(args.get("rl_objective", "max_efficiency")),
                incident_node=str(args.get("incident_node", "none")),
                episodes=int(args.get("episodes", 1)),
                seed=int(args.get("seed", 1000)),
                fps=int(args.get("fps", 10)),
            )
            return {
                "valid": err is None,
                "error": err,
                "allowlists": {
                    "profiles": list(SIM_PROFILE_META.keys()),
                    "signal_policies": list(SIM_SIGNAL_POLICY_META.keys()),
                    "routing_modes": list(SIM_ROUTING_MODE_META.keys()),
                    "rl_objectives": list(SIM_RL_OBJECTIVE_META.keys()),
                    "incident_nodes": list(SIM_INCIDENT_NODES),
                },
            }
        if name == "list_skeleton_apps":
            return {
                "skeleton": "skeleton/ (auth, config, system_probe, i18n, sim_contract, demo_engine, mcp_server)",
                "apps": [
                    {
                        "name": "traffic-sim-portal",
                        "path": "apps/traffic-sim-portal",
                        "scope": "Login + Platform Overview & Status + Traffic Micro-Simulation Control Web UI",
                    },
                    {
                        "name": "ab-benchmark-cli",
                        "path": "apps/ab-benchmark-cli",
                        "scope": "Headless A/B Policy & Sensitivity Matrix Runner CLI + HTML/CSV Scorecard",
                    },
                ],
            }
        return {"error": f"Unknown tool: {name}"}

    def handle_request(self, req: Dict[str, Any]) -> Dict[str, Any]:
        req_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "edgetrafficsim-readonly-mcp", "version": "1.0.0"},
                },
            }
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": self.tool_definitions()}}
        if method == "tools/call":
            tool_name = params.get("name", "")
            tool_args = params.get("arguments") or {}
            res = self.call_tool(tool_name, tool_args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]},
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }


def serve_stdio() -> None:
    mcp = ReadOnlyTrafficMCP()
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if "id" not in req:
            continue
        resp = mcp.handle_request(req)
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    serve_stdio()
