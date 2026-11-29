"""End-to-end API tests for App 1 Traffic Micro-Simulation Control & Scope Trimming."""

from __future__ import annotations

import sys
import tempfile
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from apps.traffic_sim_portal_loader import build_portal_app
from skeleton.config import load_portal_config


class TestSimulationPortal(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        cfg = load_portal_config(root_dir=ROOT_DIR, demo_override=True)
        cfg.data_dir = Path(self._tmp.name)
        self.client = TestClient(build_portal_app(cfg))
        self.client.post("/api/auth/demo-login")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_removed_out_of_scope_routes_return_404(self) -> None:
        for legacy in ("/api/detect-track/status", "/api/region-count/status", "/api/hailo/devices", "/api/videos/list"):
            self.assertEqual(self.client.get(legacy).status_code, 404)

    def test_seeded_history_metrics_compare_and_new_run(self) -> None:
        hist = self.client.get("/api/simulation/history?lang=en")
        self.assertEqual(hist.status_code, 200)
        runs = hist.json()["history"]
        self.assertGreaterEqual(len(runs), 2)

        rl_id = next(r["run_id"] for r in runs if r["signal_policy"] == "rl_heterognn")
        m_resp = self.client.get(f"/api/simulation/metrics/{rl_id}?lang=en")
        self.assertEqual(m_resp.status_code, 200)
        m_data = m_resp.json()
        self.assertTrue(m_data["has_real_step_metrics"])
        self.assertTrue(m_data["has_v3_telemetry"])
        self.assertEqual(len(m_data["dynamics"]), 121)
        self.assertIsNotNone(m_data["ab_comparison"])
        self.assertGreater(m_data["ab_comparison"]["throughput_delta"], 0)

        # Launch a fresh interactive simulation run
        run_resp = self.client.post(
            "/api/simulation/run",
            json={
                "episodes": 1,
                "seed": 2026,
                "profile": "demand_1.2",
                "fps": 10,
                "signal_policy": "rl_heterognn",
                "routing_mode": "rl_dynamic",
                "rl_objective": "eco_platoon",
                "incident_node": "nt5",
            },
        )
        self.assertEqual(run_resp.status_code, 200)
        new_id = run_resp.json()["run_id"]

        for _ in range(50):
            st = self.client.get("/api/simulation/status").json()
            if st["status"] == "completed":
                break
            time.sleep(0.05)

        self.assertEqual(st["status"], "completed")
        self.assertEqual(self.client.get(f"/api/simulation/download/metrics/{new_id}?type=steps").status_code, 200)
        self.assertEqual(self.client.get(f"/api/simulation/download/logs/{new_id}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/simulation/video/{new_id}").status_code, 200)
        self.assertEqual(self.client.get("/api/simulation/metrics/..%2Fbad").status_code, 404)

        del_resp = self.client.delete(f"/api/simulation/run/{new_id}")
        self.assertEqual(del_resp.status_code, 200)


if __name__ == "__main__":
    unittest.main()
