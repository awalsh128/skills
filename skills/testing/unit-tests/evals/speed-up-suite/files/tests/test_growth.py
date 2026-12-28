import pathlib
import unittest

import growth


class GrowthTest(unittest.TestCase):
    def test_simulate_100_days_reports_every_day(self):
        report = growth.simulate(days=100, seed=7)

        self.assertEqual(len(report.daily), 100)

    def test_simulate_100_days_peaks_on_the_last_day(self):
        report = growth.simulate(days=100, seed=7)

        self.assertEqual(report.peak, report.daily[-1])

    def test_simulate_100_days_reaches_known_peak(self):
        report = growth.simulate(days=100, seed=7)

        self.assertAlmostEqual(report.peak, 287.759, delta=0.001)

    def test_simulate_100_days_has_known_median(self):
        report = growth.simulate(days=100, seed=7)

        report.daily.sort()

        self.assertAlmostEqual(report.daily[50], 20.904, delta=0.001)

    def test_simulate_100_days_never_shrinks(self):
        report = growth.simulate(days=100, seed=7)

        for before, after in zip(report.daily, report.daily[1:]):
            self.assertLessEqual(before, after)

    def test_simulate_same_seed_repeats_exactly(self):
        first = growth.simulate(days=100, seed=7)
        second = growth.simulate(days=100, seed=7)

        self.assertEqual(first, second)

    def test_simulate_other_seed_differs(self):
        first = growth.simulate(days=100, seed=7)
        second = growth.simulate(days=100, seed=8)

        self.assertNotEqual(first.daily, second.daily)

    def test_simulate_one_day_peak_equals_total(self):
        # Regression: #88
        report = growth.simulate(days=1, seed=7)

        self.assertEqual(report.peak, report.total)

    def test_simulate_zero_days_raises(self):
        with self.assertRaises(ValueError):
            growth.simulate(days=0, seed=7)

    def test_chart(self):
        # Open build/growth.svg to check how the curve looks.
        report = growth.simulate(days=100, seed=7)
        pathlib.Path("build").mkdir(exist_ok=True)
        pathlib.Path("build/growth.svg").write_text(growth.chart(report))


if __name__ == "__main__":
    unittest.main()
