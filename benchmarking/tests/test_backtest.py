import tempfile
import unittest
from datetime import date
from pathlib import Path

from benchmarking.backtest import Observation, evaluate, evaluate_by_horizon, forecast, read_daily


class ReadDailyTests(unittest.TestCase):
    def read_csv(self, content: str) -> list[Observation]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "values.csv"
            path.write_text(content, encoding="utf-8")
            return read_daily(path)

    def test_reads_zero_on_a_leap_day(self):
        self.assertEqual(
            self.read_csv("date,value\n2024-02-28,4.2\n2024-02-29,0\n2024-03-01,2\n"),
            [
                Observation(date(2024, 2, 28), 4.2),
                Observation(date(2024, 2, 29), 0),
                Observation(date(2024, 3, 1), 2),
            ],
        )

    def test_rejects_missing_or_duplicate_days(self):
        for second_day in ("2024-01-01", "2024-01-03"):
            with self.subTest(second_day=second_day):
                with self.assertRaisesRegex(ValueError, "consecutive"):
                    self.read_csv(f"date,value\n2024-01-01,0\n{second_day},5\n")

    def test_rejects_invalid_sales(self):
        for value in ("-1", "nan", "inf", ""):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.read_csv(f"date,value\n2024-01-01,{value}\n")


class DirectForecastTests(unittest.TestCase):
    def test_rejects_invalid_method_or_horizon(self):
        with self.assertRaisesRegex(ValueError, "unknown forecasting method: meen7"):
            forecast([10, 20], 2, "meen7")
        for horizon in (0, -1):
            with self.subTest(horizon=horizon), self.assertRaisesRegex(ValueError, "horizon"):
                forecast([10, 20], horizon, "last")

    def test_method_history_boundaries(self):
        cases = (
            ("last", 1, [1, 1]),
            ("weekday", 7, [1, 2]),
            ("mean7", 7, [4, 4]),
            ("weekday-median3", 21, [8, 9]),
        )
        for method, days, expected in cases:
            history = list(range(1, days + 1))
            with self.subTest(method=method):
                with self.assertRaisesRegex(ValueError, f"at least {days} daily sales"):
                    forecast(history[:-1], 2, method)
                self.assertEqual(forecast(history, 2, method), expected)

    def test_weekday_repeats_the_last_seven_sales(self):
        history = list(range(1, 8)) + list(range(11, 18))
        self.assertEqual(forecast(history, 8, "weekday"), [11, 12, 13, 14, 15, 16, 17, 11])

    def test_mean7_averages_only_the_last_seven_sales(self):
        history = list(range(1, 8)) + list(range(11, 18))
        self.assertEqual(forecast(history, 2, "mean7"), [14, 14])


class EvaluateTests(unittest.TestCase):
    def setUp(self):
        self.sales = [
            Observation(date(2024, 1, day), value)
            for day, value in enumerate((2, 5, 8, 3), start=1)
        ]

    def test_metrics_over_two_cutoffs(self):
        results = evaluate(self.sales, date(2024, 1, 1), date(2024, 1, 2), 2)
        self.assertEqual(results["windows"], 2)
        self.assertEqual(results["predictions"], 4)
        self.assertEqual(results["mae"], 14 / 4)
        self.assertEqual(results["wape"], 14 / 24)

    def test_zero_actuals_leave_wape_undefined(self):
        sales = [Observation(date(2024, 1, 1), 3), Observation(date(2024, 1, 2), 0)]
        results = evaluate(sales, sales[0].day, sales[0].day, 1)
        self.assertEqual(results["mae"], 3)
        self.assertIsNone(results["wape"])

    def test_rejects_incomplete_evaluation_window(self):
        with self.assertRaisesRegex(ValueError, "full horizon"):
            evaluate(self.sales, date(2024, 1, 2), date(2024, 1, 3), 2)

    def test_weekday_uses_only_history_for_forecasts_beyond_seven_days(self):
        history = (1, 2, 3, 4, 5, 6, 7)
        future = (8, 2, 3, 4, 5, 6, 7, 9)
        sales = [
            Observation(date(2024, 1, day), value)
            for day, value in enumerate(history + future, start=1)
        ]
        results = evaluate(sales, sales[6].day, sales[6].day, 8, method="weekday")
        self.assertEqual(results["mae"], (7 + 8) / 8)

    def test_mean7_excludes_cutoff_future(self):
        sales = [Observation(date(2024, 1, day), day) for day in range(1, 11)]
        results = evaluate(sales, sales[7].day, sales[7].day, 2, method="mean7")
        self.assertEqual(results["mae"], 4.5)

    def test_weekly_methods_require_seven_days_of_history(self):
        for method in ("weekday", "mean7"):
            with self.subTest(method=method):
                with self.assertRaisesRegex(ValueError, "requires 7 observations"):
                    evaluate(self.sales, self.sales[1].day, self.sales[1].day, 1, method=method)

    def test_direct_evaluation_rejects_invalid_sales(self):
        for evaluator in (evaluate, evaluate_by_horizon):
            for bad in (-1.0, float("nan"), float("inf"), float("-inf")):
                for index in (0, 1):
                    with self.subTest(evaluator=evaluator.__name__, bad=bad, index=index):
                        rows = self.sales[:]
                        day = rows[index].day
                        rows[index] = Observation(day, bad)
                        with self.assertRaisesRegex(ValueError, f"{day}.*finite, nonnegative"):
                            evaluator(rows, rows[0].day, rows[0].day, 1)

    def test_direct_evaluation_rejects_irregular_dates(self):
        for days in ((1, 3, 4), (1, 1, 2), (2, 1, 3)):
            with self.subTest(days=days):
                sales = [Observation(date(2024, 1, day), value)
                         for day, value in zip(days, (5, 50, 4))]
                with self.assertRaisesRegex(ValueError, "consecutive and ascending"):
                    evaluate(sales, sales[0].day, sales[0].day, 1)

    def test_direct_evaluation_accepts_consecutive_leap_dates(self):
        sales = [Observation(date(2024, 2, 28), 5), Observation(date(2024, 2, 29), 9),
                 Observation(date(2024, 3, 1), 5)]
        result = evaluate(sales, sales[0].day, sales[1].day, 1)
        self.assertEqual(result["mae"], 4)
        self.assertEqual(result["wape"], 8 / 14)
