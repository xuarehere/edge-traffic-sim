"""Tests for EdgeTrafficSim App 2 (Headless A/B Policy & Sensitivity Matrix CLI)."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


class TestABBenchmarkCLI(unittest.TestCase):
    def test_cli_generates_json_csv_and_html(self) -> None:
        cli_path = ROOT_DIR / "apps" / "ab-benchmark-cli" / "cli.py"
        spec = importlib.util.spec_from_file_location("ab_cli_test_mod", cli_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "ab_reports"
            rc = mod.main([
                "--profiles", "baseline,demand_1.2",
                "--incident", "nt2",
                "--seed", "1000",
                "--output-dir", str(out_dir),
            ])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "ab_matrix.json").is_file())
            self.assertTrue((out_dir / "ab_matrix.csv").is_file())
            self.assertTrue((out_dir / "ab_scorecard.html").is_file())
            data = json.loads((out_dir / "ab_matrix.json").read_text(encoding="utf-8"))
            self.assertEqual(len(data["results"]), 6)
            self.assertEqual(len(data["ab_comparisons"]), 2)
            self.assertIn("EdgeTrafficSim", (out_dir / "ab_scorecard.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
