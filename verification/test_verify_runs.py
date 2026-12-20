#!/usr/bin/env python3
"""Stdlib tests: python3 -m unittest verification/test_verify_runs.py."""

import contextlib
import csv
import io
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from verification import verify_runs as verify


class GeometryTests(unittest.TestCase):
    def assertVectorClose(self, actual, expected, tolerance=1e-8):
        for a, b in zip(actual, expected):
            self.assertAlmostEqual(a, b, delta=tolerance)

    def test_wgs84_known_axes(self):
        self.assertVectorClose(verify.lla_to_ecef(0, 0, 0), (6378137.0, 0, 0))
        self.assertVectorClose(verify.lla_to_ecef(0, 90, 0), (0, 6378137.0, 0))
        self.assertVectorClose(verify.lla_to_ecef(90, 0, 0), (0, 0, 6356752.314245179))
        # At lat=lon=0: E=delta_y, N=delta_z, U=delta_x.
        rotation = verify.enu_matrix(0, 0)
        self.assertVectorClose(verify.ecef_to_enu((6378140, 4, 5), (6378137, 0, 0), rotation), (4, 5, 3))

    def test_geodetic_and_enu_round_trip(self):
        for lla in (verify.REF_LLA, (-35.2, -70.8, 1250), (0, 180, -30), (80, 42, 200)):
            with self.subTest(lla=lla):
                origin = verify.lla_to_ecef(*lla)
                lat, lon, height = verify.ecef_to_lla(origin)
                self.assertVectorClose((math.degrees(lat), math.degrees(lon), height), lla, 1e-7)
                rotation = verify.enu_matrix(lat, lon)
                for enu in ((0, 0, 0), (3, -4, 12), (-1000, 200, -50)):
                    xyz = verify.enu_to_ecef(enu, origin, rotation)
                    self.assertVectorClose(verify.ecef_to_enu(xyz, origin, rotation), enu)

    def test_exact_pole_and_origin(self):
        lat, _, height = verify.ecef_to_lla((0, 0, 6356752.314245179))
        self.assertAlmostEqual(lat, math.pi / 2)
        self.assertAlmostEqual(height, 0)
        with self.assertRaisesRegex(ValueError, "no geodetic"):
            verify.ecef_to_lla((0, 0, 0))


class MetricTests(unittest.TestCase):
    def setUp(self):
        self.origin = (6378137.0, 0.0, 0.0)
        self.rotation = verify.enu_matrix(0, 0)

    def fixes(self, enus, convergence=None):
        if convergence is None:
            convergence = [True] * len(enus)
        return [verify.Fix(i, verify.enu_to_ecef(enu, self.origin, self.rotation), conv)
                for i, (enu, conv) in enumerate(zip(enus, convergence))]

    def test_scatter_accuracy_and_population_formulas(self):
        # Symmetric errors keep the mean on the equator and ENU axes exact.
        fixes = self.fixes([(-3, -4, -12), (0, 0, 0), (3, 4, 12)])
        result = verify.score(fixes, self.origin)
        for key in ("h_spread", "hRMS"):
            self.assertAlmostEqual(result[key], math.sqrt(50 / 3))
        for key in ("h95_spread", "h95"):
            self.assertAlmostEqual(result[key], 5)
        for key in ("v_spread", "vRMS"):
            self.assertAlmostEqual(result[key], math.sqrt(96))
        for key in ("biasE", "biasN", "biasU"):
            self.assertAlmostEqual(result[key], 0)
        self.assertEqual(result["conv_pct"], 100)

    def test_bias_is_not_scatter(self):
        fixes = [verify.Fix(i, (6378147.0 + u, 0, 0), True)
                 for i, u in enumerate((-2, 2))]
        result = verify.score(fixes, self.origin)
        self.assertEqual(result["v_spread"], 2)
        self.assertEqual(result["biasU"], 10)
        self.assertEqual(result["vRMS"], math.sqrt(104))
        self.assertEqual(result["h_spread"], 0)

    def test_all_versus_converged_recentered(self):
        fixes = [verify.Fix(i, (6378137.0 + u, 0, 0), conv)
                 for i, (u, conv) in enumerate(((-2, True), (2, True), (30, False)))]
        all_epochs = verify.score(fixes)
        converged = verify.score([f for f in fixes if f.conv])
        self.assertEqual(all_epochs["epochs"], 3)
        self.assertAlmostEqual(all_epochs["conv_pct"], 200 / 3)
        self.assertAlmostEqual(all_epochs["v_spread"], math.sqrt(608 / 3))
        self.assertEqual(converged["epochs"], 2)
        self.assertEqual(converged["conv_pct"], 100)
        self.assertEqual(converged["v_spread"], 2)

    def test_linear_percentile(self):
        self.assertEqual(verify.percentile95([0, 10]), 9.5)
        self.assertEqual(verify.percentile95([7]), 7)
        self.assertAlmostEqual(verify.percentile95([20, 0, 10]), 19)

    def test_common_converged_joins_epoch_ids(self):
        left = [verify.Fix(i, self.origin, c) for i, c in ((5, True), (8, False), (9, True), (12, True))]
        right = [verify.Fix(i, self.origin, c) for i, c in ((9, True), (5, True), (8, True), (12, False))]
        a, b = verify.common_converged(left, right)
        self.assertEqual([f.epoch for f in a], [5, 9])
        self.assertEqual([f.epoch for f in b], [9, 5])

    def test_empty_selections_fail(self):
        with self.assertRaisesRegex(ValueError, "empty"):
            verify.score([])
        with self.assertRaisesRegex(ValueError, "no common"):
            verify.common_converged(self.fixes([(0, 0, 0)]), [])


class ArchiveTests(unittest.TestCase):
    def test_real_archives_cli(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        # A foreign cwd verifies that the default root is script-relative.
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-S", str(Path(verify.__file__).resolve())],
                                    cwd=directory, env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for label in ("Verification PASS", "Accuracy vs Surveyed Truth",
                      "Scatter Around Mean (No Ground Truth)", "v_spread (m)",
                      "common-converged", "converged only", "s (m)"):
            self.assertIn(label, result.stdout)

    def test_mismatch_returns_nonzero_and_names_exact_metric(self):
        # Copy real inputs; never alter an archived comparison or solver file.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for folder in verify.REQUIRED:
                shutil.copytree(verify.ROOT / folder, root / folder,
                                ignore=lambda _, names: [n for n in names if not n.endswith((".csv", ".json"))])
            path = root / "run28" / "comparison.csv"
            with path.open(newline="", encoding="utf-8") as stream:
                reader = csv.DictReader(stream)
                fields, rows = reader.fieldnames, list(reader)
            rows[0]["v_spread"] = str(float(rows[0]["v_spread"]) + 0.01)
            with path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            result = subprocess.run([sys.executable, "-S", str(Path(verify.__file__).resolve()),
                                     "--root", str(root)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("Verification FAILED", result.stdout)
        self.assertIn("| run28 | LS | v_spread |", result.stdout)
        self.assertNotIn("Verification PASS", result.stdout)

    def test_missing_input_returns_nonzero_cleanly(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = verify.main(["--root", directory])
        self.assertEqual(code, 1)
        self.assertIn("Verification FAILED", output.getvalue())
        self.assertIn("config.json", output.getvalue())

    def test_invalid_or_duplicate_rows_fail(self):
        for bad_row in ("0,nan,0,0,9,2,True,1,2", "0,6378137,0,0,9,2,maybe,1,2",
                        "0,6378137,0,0,9,2,True,1,2\n0,6378137,0,0,9,2,True,1,2"):
            with self.subTest(row=bad_row), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "out.csv"
                path.write_text("epoch,x,y,z,nsat,iters,conv,res_rms,res_max\n" + bad_row + "\n", encoding="utf-8")
                with self.assertRaises(ValueError):
                    verify.read_fixes(path)


if __name__ == "__main__":
    unittest.main()
