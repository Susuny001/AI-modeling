"""Keep the documented forecasting example reproducible from the repository root."""

import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]


class SalesExampleCLITests(unittest.TestCase):
    def test_readme_comparison(self):
        run = subprocess.run(
            [sys.executable, "-B", "-m", "benchmarking.backtest",
             "benchmarking/fixtures/daily_sales.csv", "--first-cutoff", "2024-01-14",
             "--last-cutoff", "2024-01-21", "--compare"],
            cwd=ROOT, capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        results = json.loads(run.stdout)
        # Eight cutoffs x seven leads; overlapping target dates count once per forecast.
        absolute_errors = {"last": 330, "weekday": 56, "mean7": 252}
        self.assertEqual(set(results), set(absolute_errors))
        for method, error_sum in absolute_errors.items():
            with self.subTest(method=method):
                result = results[method]
                self.assertEqual(result["windows"], 8)
                self.assertEqual(result["predictions"], 56)
                self.assertAlmostEqual(result["mae"], error_sum / 56)
                self.assertAlmostEqual(result["wape"], error_sum / 1148)
