"""Run: python3 -S -m unittest -v experiments/test_topic1_adaptive_lqlc.py."""

import math
from pathlib import Path
import sys
import unittest

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments import topic1_adaptive_lqlc as model


class LinearAlgebraTests(unittest.TestCase):
    def test_partial_pivot_and_known_solution(self):
        matrix = [[0.0, 2.0, 1.0], [1.0, -2.0, -3.0], [2.0, 3.0, 1.0]]
        original = [row[:] for row in matrix]
        expected = [2.0, -1.0, 3.0]
        result = model.solve_linear(matrix, [model.dot(row, expected) for row in matrix])
        for actual, target in zip(result, expected):
            self.assertAlmostEqual(actual, target, places=12)
        self.assertEqual(matrix, original)
        with self.assertRaises(ValueError):
            model.solve_linear([[1.0, 2.0], [2.0, 4.0]], [1.0, 2.0])

    def test_vdop_analytic_and_weight_scaling(self):
        # Six orthogonal +/- axis LOS vectors for each clock: H' H is
        # diag(4,4,4,6,6), so vertical variance is 1/4 at any latitude.
        rows = []
        for clock in (3, 4):
            for axis in range(3):
                for sign in (-1, 1):
                    row = [0.0] * 5
                    row[axis], row[clock] = sign, 1.0
                    rows.append(row)
        rx = model.lla_to_ecef(22.3, 114.2, 30.0)
        self.assertAlmostEqual(model.vdop(rows, [1.0] * 12, rx), 0.5, places=12)
        self.assertAlmostEqual(model.vdop(rows, [4.0] * 12, rx), 0.25, places=12)

    def test_vdop_includes_clock_coupling(self):
        # At (lat,lon)=(0,0), Up is ECEF X. X/clock-1 block is
        # [[2,1],[1,2]], giving Q_Up,Up=2/3, rather than 1/2.
        rows = [[1, 0, 0, 1, 0], [0, 0, 0, 1, 0],
                [1, 0, 0, 0, 0], [0, 1, 0, 0, 0],
                [0, 0, 1, 0, 0], [0, 0, 0, 0, 1]]
        self.assertAlmostEqual(model.vdop(rows, [1.0] * 6,
                                         model.lla_to_ecef(0, 0, 0)), math.sqrt(2 / 3), places=12)

    def test_coordinate_round_trip_and_noise_convention(self):
        for expected in ((22.3, 114.2, 30.0), (-33.0, -70.0, 1000.0), (0.0, 0.0, 0.0)):
            lat, lon, height = model.ecef_to_lla(model.lla_to_ecef(*expected))
            self.assertAlmostEqual(math.degrees(lat), expected[0], places=8)
            self.assertAlmostEqual(math.degrees(lon), expected[1], places=8)
            self.assertAlmostEqual(height, expected[2], places=5)
        self.assertEqual(model.sigma_i(math.pi / 2), 1.0)
        self.assertAlmostEqual(model.sigma_i(math.pi / 6), math.sqrt(1.5), places=12)
        self.assertEqual(model.lqlc_weight(0.0, 0.3), 1.0)
        self.assertEqual(model.lqlc_weight(50.0, math.inf), 1.0)


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.epochs = model.load_epochs()
        cls.results, cls.summaries = model.benchmark(cls.epochs, scenarios=(0, 2))

    def test_all_epochs_and_injection_rules(self):
        self.assertEqual(len(self.epochs), 598)
        for epoch in self.epochs:
            self.assertEqual({sat[3] for sat in epoch.satellites}, {1, 8})
            for scenario, offsets in ((1, [20.0]), (2, [50.0]), (3, [25.0, 40.0])):
                changed = model.inject(epoch, scenario)
                actual = [b - a for a, b in zip(epoch.ranges, changed.ranges) if a != b]
                self.assertEqual(sorted(actual), offsets)
                self.assertEqual(changed.ranges[epoch.number % len(epoch.ranges)] -
                                 epoch.ranges[epoch.number % len(epoch.ranges)], offsets[0])
                if scenario == 3:
                    for system in (1, 8):
                        self.assertTrue(any(sat[3] == system and a == b for sat, a, b in
                                            zip(epoch.satellites, epoch.ranges, changed.ranges)))

    def test_clean_vertical_spread(self):
        clean = self.summaries[0]
        wls = clean["WLS"]["v_spread"]
        adaptive = clean["Adaptive_GG_LQLC"]["v_spread"]
        self.assertLessEqual(abs(adaptive / wls - 1), 0.10)
        self.assertLess(adaptive, 4.0)
        self.assertGreater(clean["LQLC_s0.3"]["v_spread"], adaptive)

    def test_severe_outlier_reduction_and_convergence(self):
        severe = self.summaries[2]
        adaptive = severe["Adaptive_GG_LQLC"]
        self.assertGreaterEqual(adaptive["conv_pct"], 98.0)
        self.assertEqual(adaptive["missing"], 0)
        for baseline in ("LS", "WLS"):
            # Nine-satellite Sai Sha geometry: >50% H and >55% V reduction.
            for metric, fraction in (("hRMSE_vs_clean_WLS", 0.50),
                                     ("vRMSE_vs_clean_WLS", 0.45)):
                with self.subTest(baseline=baseline, metric=metric):
                    self.assertLess(adaptive[metric], fraction * severe[baseline][metric])

    def test_guardrail_per_epoch(self):
        for scenario in (0, 2):
            for adaptive, baseline in zip(self.results[scenario]["Adaptive_GG_LQLC"],
                                          self.results[scenario]["WLS"]):
                self.assertIsNotNone(adaptive)
                self.assertTrue(adaptive.converged)
                self.assertLessEqual(adaptive.vdop / baseline.vdop, model.VDOP_CAP + 1e-12)

    def test_accelerated_fits_satisfy_original_weight_equation(self):
        # Acceleration must solve the prescribed estimator, including its
        # weights, rather than merely declare a small backtracking step done.
        for fit in self.results[2]["Adaptive_GG_LQLC"]:
            weights = model.weights_for(fit.residuals, fit.sigmas, "Weighted_LQLC", fit.scale)
            self.assertEqual(weights, fit.weights)
            rhs = [sum(h[j] * w * y for h, w, y in zip(fit.rows, weights, fit.residuals))
                   for j in range(len(fit.theta))]
            step = model.solve_linear(model.normal_matrix(fit.rows, weights), rhs)
            self.assertLess(math.hypot(*step[:3]), model.TOL)


if __name__ == "__main__":
    unittest.main(verbosity=2)
