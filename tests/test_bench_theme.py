"""Performance benchmark contract: JSON keys, budgets, and --check."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "tools" / "bench_theme.py"
BUDGETS = ROOT / "tools" / "perf_budgets.json"


class BenchTests(unittest.TestCase):
    def test_budgets_are_positive_numbers(self):
        budgets = json.loads(BUDGETS.read_text())
        self.assertTrue(budgets)
        self.assertTrue(all(isinstance(v, (int, float)) and v > 0 for v in budgets.values()))

    def test_json_output_has_measurements_and_passes_check(self):
        r = subprocess.run([sys.executable, str(BENCH), "--json", "--check"], cwd=str(ROOT),
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(data["ok"])
        for key in ("version_ms", "help_ms", "docs_check_ms", "verify_check_ms"):
            self.assertIn(key, data["measured_ms"])
            self.assertLessEqual(data["measured_ms"][key], data["budgets_ms"][key])


if __name__ == "__main__":
    unittest.main()
