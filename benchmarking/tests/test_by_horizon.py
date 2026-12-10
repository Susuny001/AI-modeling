import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from math import fsum
from pathlib import Path

from benchmarking.backtest import Observation, evaluate_by_horizon


ROOT = Path(__file__).resolve().parents[2]
FIRST = date(2030, 1, 1)


def series(values):
    return [Observation(FIRST + timedelta(days=i), v) for i, v in enumerate(values)]


class ByHorizonTests(unittest.TestCase):
    def test_overlapping_cutoffs(self):
        source = series([2, 5, 8, 3])
        report = evaluate_by_horizon(source, source[0].day, source[1].day, 2)
        self.assertEqual(report['by_horizon'], [
            {'lead_days': 1, 'predictions': 2, 'mae': 3, 'wape': 6 / 13},
            {'lead_days': 2, 'predictions': 2, 'mae': 4, 'wape': 8 / 11},
        ])
        self.assertEqual((report['predictions'], report['mae'], report['wape']),
                         (4, 3.5, 14 / 24))

    def test_zero_lead_does_not_erase_its_loss_from_overall(self):
        source = series([9, 0, 6])
        report = evaluate_by_horizon(source, FIRST, FIRST, 2)
        self.assertIsNone(report['by_horizon'][0]['wape'])
        self.assertEqual(report['by_horizon'][0]['mae'], 9)
        self.assertEqual(report['by_horizon'][1]['wape'], 0.5)
        self.assertEqual(report['wape'], 2)

    def test_unrepresentable_lead_ratio_is_not_reported_as_zero_sales(self):
        with self.assertRaisesRegex(OverflowError, 'lead 1'):
            evaluate_by_horizon(series([2., 1e-320, 2.]), FIRST, FIRST, 2)

    def test_all_methods_against_an_independent_multiweek_oracle(self):
        vals = [(i * 17 + (i % 5) ** 2) % 43 / 4 for i in range(39)]
        source = series(vals)
        for method in ('last', 'weekday', 'mean7'):
            with self.subTest(method=method):
                report = evaluate_by_horizon(source, source[9].day, source[20].day, 12, method)
                self.assertEqual(len(report['by_horizon']), 12)
                losses, observed = [], []
                for lead in range(1, 13):
                    errors, actuals = [], []
                    for c in range(9, 21):
                        if method == 'weekday':
                            # Walk backward from the target to its latest known same weekday.
                            idx = c + lead
                            while idx > c:
                                idx -= 7
                            prediction = vals[idx]
                        elif method == 'mean7':
                            prediction = sum(vals[c - 6:c + 1]) / 7
                        else:
                            prediction = vals[c]
                        actuals.append(vals[c + lead])
                        errors.append(abs(prediction - vals[c + lead]))
                    loss, actual = fsum(errors), fsum(actuals)
                    losses.append(loss)
                    observed.append(actual)
                    self.assertEqual(report['by_horizon'][lead - 1], {
                        'lead_days': lead, 'predictions': 12, 'mae': loss / 12,
                        'wape': loss / actual if actual else None,
                    })
                self.assertAlmostEqual(report['mae'], fsum(losses) / 144)
                self.assertAlmostEqual(report['wape'], fsum(losses) / fsum(observed))

    def test_cli_reports_overall_wape_overflow_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as temp:
            csv_path = Path(temp) / 'extreme.csv'
            csv_path.write_text('date,value\n2030-01-01,2\n2030-01-02,1e-320\n', encoding='utf-8')
            common = [sys.executable, '-B', '-m', 'benchmarking.backtest', str(csv_path),
                      '--first-cutoff', '2030-01-01', '--last-cutoff', '2030-01-01', '--horizon', '1']
            for opts in ([], ['--by-horizon']):
                with self.subTest(opts=opts):
                    result = subprocess.run(common + opts, cwd=ROOT, capture_output=True,
                                            text=True, timeout=15)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(result.stdout, '')
                    self.assertIn('Overall WAPE exceeds the supported numeric range', result.stderr)
                    self.assertNotIn('Traceback', result.stderr)

    def test_cli_is_opt_in_in_single_and_compare_modes(self):
        with tempfile.TemporaryDirectory() as temp:
            csv_path = Path(temp) / 'synthetic.csv'
            csv_path.write_text('date,value\n' + ''.join(
                f'{row.day},{row.value}\n' for row in series(range(1, 16))), encoding='utf-8')
            common = [sys.executable, '-B', '-m', 'benchmarking.backtest', str(csv_path),
                      '--first-cutoff', '2030-01-07', '--last-cutoff', '2030-01-09', '--horizon', '3']
            def run(*opts):
                p = subprocess.run(common + list(opts), cwd=ROOT, capture_output=True,
                                   text=True, timeout=15)
                self.assertEqual(p.returncode, 0, p.stderr)
                return json.loads(p.stdout)
            single = run('--method', 'weekday')
            detail = run('--method', 'weekday', '--by-horizon')
            self.assertEqual(len(detail.pop('by_horizon')), 3)
            self.assertEqual(detail, single)
            base = run('--compare')
            expanded = run('--compare', '--by-horizon')
            self.assertEqual(set(expanded), {'last', 'weekday', 'mean7'})
            for entry in expanded.values():
                self.assertEqual(len(entry.pop('by_horizon')), 3)
            self.assertEqual(base, expanded)
