"""Tests for read-only MCP diagnostics and secret hygiene boundaries."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from skeleton.config import load_portal_config
from skeleton.demo_engine import seed_initial_demo_runs
from skeleton.mcp_server import ReadOnlyTrafficMCP


class TestMCPAndHygiene(unittest.TestCase):
    def test_readonly_mcp_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_portal_config(root_dir=ROOT_DIR, demo_override=True)
            cfg.data_dir = Path(tmp)
            seed_initial_demo_runs(cfg)
            mcp = ReadOnlyTrafficMCP(cfg=cfg)

            init_resp = mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
            self.assertEqual(init_resp["result"]["serverInfo"]["name"], "edgetrafficsim-readonly-mcp")

            list_resp = mcp.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            tool_names = [t["name"] for t in list_resp["result"]["tools"]]
            self.assertIn("get_system_health", tool_names)
            self.assertIn("list_skeleton_apps", tool_names)

            health_resp = mcp.handle_request({
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "get_system_health", "arguments": {}},
            })
            health_payload = json.loads(health_resp["result"]["content"][0]["text"])
            self.assertEqual(health_payload["config"]["admin_password"], "******")
            self.assertEqual(health_payload["config"]["auth_secret_token"], "******")

            cmp_resp = mcp.handle_request({
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "compare_simulation_runs",
                    "arguments": {"current_run_id": "sim_demo_rl_optimal"},
                },
            })
            cmp_payload = json.loads(cmp_resp["result"]["content"][0]["text"])
            self.assertGreater(cmp_payload["comparison"]["throughput_delta"], 0)


if __name__ == "__main__":
    unittest.main()
