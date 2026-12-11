import json
import subprocess
import sys
import unittest
from pathlib import Path

from benchmarking.backtest import LOOKBACK


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "benchmarking" / "fixtures" / "daily_sales.csv"
STANDARD = ("last", "weekday", "mean7")


def cli(*options, cutoff="2024-01-21"):
    return subprocess.run(
        [sys.executable, "-B", "-m", "benchmarking.backtest", str(FIXTURE),
         "--first-cutoff", cutoff, "--last-cutoff", cutoff, *options],
        cwd=ROOT, capture_output=True, text=True,
    )


class AllMethodsCliTests(unittest.TestCase):
    def test_comparison_matches_individual_reports_with_and_without_leads(self):
        for extra in ((), ("--by-horizon",)):
            with self.subTest(extra=extra):
                expected = {}
                for name in LOOKBACK:
                    report = cli("--method", name, *extra)
                    self.assertEqual(report.returncode, 0, report.stderr)
                    expected[name] = json.loads(report.stdout)
                all_methods = cli("--all-methods", *extra)
                self.assertEqual(all_methods.returncode, 0, all_methods.stderr)
                self.assertIn("weekday-median3", expected)
                self.assertEqual(json.loads(all_methods.stdout), expected)
                standard = cli("--compare", *extra)
                self.assertEqual(standard.returncode, 0, standard.stderr)
                original = {name: expected[name] for name in STANDARD}
                self.assertEqual(standard.stdout, json.dumps(original, indent=2) + "\n")

    def test_legacy_compare_abbreviations_still_work(self):
        expected = cli("--compare", cutoff="2024-01-07")
        self.assertEqual(expected.returncode, 0, expected.stderr)
        for prefix in ("--c", "--co", "--com", "--comp", "--compa", "--compar"):
            with self.subTest(prefix=prefix):
                result = cli(prefix, cutoff="2024-01-07")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, expected.stdout)

    def test_insufficient_history_is_not_silently_skipped(self):
        self.assertEqual(cli("--compare", cutoff="2024-01-07").returncode, 0)
        result = cli("--all-methods", cutoff="2024-01-20")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("weekday-median3 requires 21 observations", result.stderr)

    def test_all_is_exclusive_with_other_selection_flags(self):
        for other in (("--compare",), ("--method", "last")):
            with self.subTest(other=other):
                result = cli("--all-methods", *other)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("not allowed with argument", result.stderr)
