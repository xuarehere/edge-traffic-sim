"""Property-based & deterministic invariant tests for EdgeTrafficSim (Property 1..6)."""

from __future__ import annotations

import importlib.util
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from skeleton.config import redact_secrets
from skeleton.demo_engine import run_sandbox_simulation
from skeleton.i18n import check_catalog_parity
from skeleton.sim_contract import (
    SIM_INCIDENT_NODES,
    SIM_PROFILE_META,
    SIM_RL_OBJECTIVE_META,
    SIM_ROUTING_MODE_META,
    SIM_SIGNAL_POLICY_META,
    build_ab_comparison,
    parse_sim_run_summary,
    safe_run_dir,
    validate_sim_params,
)


class TestProperties(unittest.TestCase):
    def test_property_1_secret_redaction_boundary(self) -> None:
        """Validates: Property 1 (R2.2) — Recursive secret key scrubbing preserving None."""
        rng = random.Random(2026)
        secret_keys = ["password", "token", "secret", "api_key", "private_key", "ssh_pass"]
        for _ in range(30):
            key = rng.choice(secret_keys)
            val = None if rng.random() < 0.3 else f"val_{rng.randint(100, 999)}"
            payload = {
                "public": "192.0.2.10",
                "nested": [{"ok": True, key: val}],
                key.upper(): val,
            }
            cleaned = redact_secrets(payload)
            expected = None if val is None else "******"
            self.assertEqual(cleaned["nested"][0][key], expected)
            self.assertEqual(cleaned[key.upper()], expected)
            self.assertEqual(cleaned["public"], "192.0.2.10")

    def test_property_2_path_traversal_containment(self) -> None:
        """Validates: Property 2 (R3.2) — safe_run_dir rejects traversal and escapes."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "runs"
            root.mkdir(parents=True)
            bad_ids = ["", ".", "..", "../etc", "a/b", "a\\b", ".hidden", "sim/../../x"]
            for bad in bad_ids:
                with self.assertRaises((ValueError, PermissionError)):
                    safe_run_dir(root, bad)
            good = safe_run_dir(root, "sim_20261129_demo")
            self.assertEqual(good.parent, root.resolve())

    def test_property_3_allowlist_and_determinism(self) -> None:
        """Validates: Property 3 (R3.1, R3.3) — Allowlist validation & seeded determinism."""
        self.assertIsNotNone(validate_sim_params("bad_profile", "rl_heterognn", "rl_dynamic", "max_efficiency", "none", 1, 1000, 10))
        self.assertIsNotNone(validate_sim_params("baseline", "bad_policy", "rl_dynamic", "max_efficiency", "none", 1, 1000, 10))
        self.assertIsNotNone(validate_sim_params("baseline", "rl_heterognn", "rl_dynamic", "max_efficiency", "nt9", 1, 1000, 10))
        self.assertIsNotNone(validate_sim_params("baseline", "rl_heterognn", "rl_dynamic", "max_efficiency", "none", 9, 1000, 10))
        self.assertIsNotNone(validate_sim_params("baseline", "rl_heterognn", "rl_dynamic", "max_efficiency", "none", 1, -1, 10))
        self.assertIsNotNone(validate_sim_params("baseline", "rl_heterognn", "rl_dynamic", "max_efficiency", "none", 1, 1000, 30))

        rng = random.Random(2026)
        with tempfile.TemporaryDirectory() as tmp:
            for i in range(4):
                prof = rng.choice(list(SIM_PROFILE_META.keys()))
                pol = rng.choice(list(SIM_SIGNAL_POLICY_META.keys()))
                rt = rng.choice(list(SIM_ROUTING_MODE_META.keys()))
                obj = rng.choice(list(SIM_RL_OBJECTIVE_META.keys()))
                inc = rng.choice(list(SIM_INCIDENT_NODES))
                seed = rng.randint(1, 99999)
                self.assertIsNone(validate_sim_params(prof, pol, rt, obj, inc, 1, seed, 10))
                m1 = run_sandbox_simulation(Path(tmp) / f"a_{i}", prof, pol, rt, obj, inc, 1, seed, 10, step_delay_s=0.0)
                m2 = run_sandbox_simulation(Path(tmp) / f"b_{i}", prof, pol, rt, obj, inc, 1, seed, 10, step_delay_s=0.0)
                self.assertEqual(m1, m2)

    def test_property_4_rl_dominance_under_bottleneck(self) -> None:
        """Validates: Property 4 (R4.1) — RL + Dynamic Rerouting outperforms Fixed-Time + Static."""
        with tempfile.TemporaryDirectory() as tmp:
            base_dir = Path(tmp) / "base"
            rl_dir = Path(tmp) / "rl"
            base = run_sandbox_simulation(base_dir, "demand_1.2", "fixed_time", "static_route", "balanced", "nt2", 1, 1000, 10, step_delay_s=0.0)
            rl = run_sandbox_simulation(rl_dir, "demand_1.2", "rl_heterognn", "rl_dynamic", "max_efficiency", "nt2", 1, 1000, 10, step_delay_s=0.0)
            self.assertGreater(rl["throughput_veh"], base["throughput_veh"])
            self.assertLess(rl["wait_time_s"], base["wait_time_s"])
            self.assertEqual(base["rerouted_total"], 0)
            self.assertGreater(rl["rerouted_total"], 0)

    def test_property_5_dual_app_contract_parity(self) -> None:
        """Validates: Property 5 (R5.1) — App 1 & App 2 share identical skeleton A/B math."""
        cli_path = ROOT_DIR / "apps" / "ab-benchmark-cli" / "cli.py"
        spec = importlib.util.spec_from_file_location("ab_cli_mod", cli_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as tmp:
            out_root = Path(tmp) / "ab_out"
            payload = mod.run_benchmark_matrix(out_root, ["demand_1.2"], "nt2", seed=1000)
            ab_cli = payload["ab_comparisons"][0]

            rl_dir = out_root / "runs" / "demand_1.2_rl_heterognn_dynamic_s1000"
            base_dir = out_root / "runs" / "demand_1.2_fixed_baseline_s1000"
            ab_portal = build_ab_comparison(
                rl_dir.name,
                parse_sim_run_summary(rl_dir, lang="en"),
                base_dir.name,
                parse_sim_run_summary(base_dir, lang="en"),
                lang="en",
            )
            assert ab_portal is not None
            self.assertEqual(ab_cli["throughput_delta"], ab_portal["throughput_delta"])
            self.assertEqual(ab_cli["wait_time_delta"], ab_portal["wait_time_delta"])

    def test_property_6_bilingual_catalog_parity(self) -> None:
        """Validates: Property 6 (R6.1) — EN and zh-CN catalogs have identical keys and placeholders."""
        i18n_dir = ROOT_DIR / "apps" / "traffic-sim-portal" / "static" / "i18n"
        ok, errs = check_catalog_parity(i18n_dir / "en.json", i18n_dir / "zh-CN.json")
        self.assertTrue(ok, f"i18n parity failed: {errs}")


if __name__ == "__main__":
    unittest.main()
