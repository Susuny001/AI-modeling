import unittest
from datetime import date, timedelta
from math import fsum
from random import Random

from benchmarking.backtest import Observation, evaluate


class StreamingMetricsTests(unittest.TestCase):
    def test_generated_series_matches_materialized_oracle(self):
        rng = Random(75319)
        data = [rng.randrange(1001) / 7 if i % 6 else 0 for i in range(91)]
        rows = [Observation(date(2020, 1, 1) + timedelta(days=i), v)
                for i, v in enumerate(data)]
        for method in ("last", "weekday", "mean7"):
            for horizon in (1, 7, 19):
                with self.subTest(method=method, horizon=horizon):
                    errors, actuals = [], []
                    for c in range(12, 61):
                        week = data[c - 6:c + 1]
                        for j in range(horizon):
                            prediction = (week[j % 7] if method == "weekday" else
                                          fsum(week) / 7 if method == "mean7" else data[c])
                            actual = data[c + 1 + j]
                            actuals.append(actual)
                            errors.append(abs(actual - prediction))
                    expected = {"windows": 49, "predictions": len(errors),
                                "mae": fsum(errors) / len(errors),
                                "wape": fsum(errors) / fsum(actuals)}
                    self.assertEqual(evaluate(rows, rows[12].day, rows[60].day,
                                              horizon, method), expected)
