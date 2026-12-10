import unittest
from datetime import date, timedelta
from math import fsum
from benchmarking.backtest import Observation, evaluate_by_horizon, forecast


class WeekdayMedian3Tests(unittest.TestCase):
    def test_first_valid_cutoff_and_full_week_repetition(self):
        # Same-weekday anomalies in three different weeks keep the oracle independent.
        history = [1, 90, 3, 4, 5, 6, 7, 101, 2, 0, 14, 15, 16, 17, 11, 12, 13, 1, 25, 26, 27]
        expected = [11, 12, 3, 4, 15, 16, 17]
        self.assertEqual(forecast(history, 14, 'weekday-median3'), expected * 2)
        start = date(2020, 1, 1)
        rows = [Observation(start + timedelta(days=i), v) for i, v in enumerate(history + expected * 2)]
        with self.assertRaisesRegex(ValueError, '21 observations'):
            evaluate_by_horizon(rows, rows[19].day, rows[19].day, 8, 'weekday-median3')
        report = evaluate_by_horizon(rows, rows[20].day, rows[20].day, 14, 'weekday-median3')
        self.assertEqual((report['predictions'], report['mae'], report['wape']), (14, 0., 0.))

    def test_rolling_origin_matches_independent_oracle(self):
        start = date(2020, 1, 1)
        v = [(i*13+i*i%17)%29 for i in range(52)]
        rows = [Observation(start+timedelta(days=i), x) for i,x in enumerate(v)]
        result = evaluate_by_horizon(rows, rows[20].day, rows[29].day, 14, 'weekday-median3')
        losses, actuals = [], []
        for lead in range(1, 15):
            e, a = [], []
            for c in range(20, 30):
                target = c+lead
                candidates = [v[j] for j in range(c, -1, -1) if (target-j)%7 == 0][:3]
                pred = sorted(candidates)[1]
                a.append(v[target]); e.append(abs(v[target]-pred))
            losses.extend(e); actuals.extend(a)
            self.assertEqual(result['by_horizon'][lead-1], {'lead_days': lead, 'predictions': 10, 'mae': fsum(e)/10, 'wape': fsum(e)/fsum(a) if fsum(a) else None})
        self.assertEqual((result['mae'], result['wape']), (fsum(losses)/140, fsum(losses)/fsum(actuals)))
