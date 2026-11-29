"""Tests for Login, Demo Quick Sign-In, Logout, and Cross-Platform Overview APIs."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from apps.traffic_sim_portal_loader import build_portal_app
from skeleton.config import load_portal_config


class TestAuthAndOverview(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        cfg = load_portal_config(root_dir=ROOT_DIR, demo_override=True)
        cfg.data_dir = Path(self._tmp.name)
        self.client = TestClient(build_portal_app(cfg))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_unauthenticated_blocked(self) -> None:
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        self.assertEqual(self.client.get("/api/system/status").status_code, 401)
        self.assertEqual(self.client.get("/api/simulation/history").status_code, 401)

    def test_login_pages_and_system_status(self) -> None:
        r_login_page = self.client.get("/login")
        self.assertEqual(r_login_page.status_code, 200)
        self.assertIn("EdgeTrafficSim", r_login_page.text)

        r_meta = self.client.get("/api/meta")
        self.assertEqual(r_meta.status_code, 200)
        self.assertTrue(r_meta.json()["demo_mode"])
        self.assertEqual(r_meta.json()["default_lang"], "en")

        r_bad = self.client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})  # pragma: allowlist secret
        self.assertEqual(r_bad.status_code, 400)

        r_demo = self.client.post("/api/auth/demo-login")
        self.assertEqual(r_demo.status_code, 200)
        self.assertTrue(r_demo.json()["success"])

        r_me = self.client.get("/api/auth/me")
        self.assertEqual(r_me.status_code, 200)
        self.assertTrue(r_me.json()["authenticated"])

        r_sys = self.client.get("/api/system/status")
        self.assertEqual(r_sys.status_code, 200)
        sys_data = r_sys.json()
        self.assertEqual(sys_data["sim_backend"], "demo_sandbox")
        self.assertGreater(sys_data["memory"]["total_gb"], 0)
        self.assertGreater(sys_data["disk"]["total_gb"], 0)

        r_out = self.client.post("/api/auth/logout")
        self.assertEqual(r_out.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)


if __name__ == "__main__":
    unittest.main()
