#!/usr/bin/env python3
"""Verify archived SPP scores without importing the solver or third-party code.

Run from any directory: python3 /path/to/verification/verify_runs.py
Use --root to check another copy of the four archived run folders.

Definitions follow spp_switches.py:score: mean in ECEF, ENU axes at that
mean, population vertical standard deviation, and linear 95th percentile.
Even accuracy uses those axes, but subtracts surveyed truth rather than the
mean. No solver is executed and no files are written.
"""

import argparse
import csv
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys


WGS84_A = 6378137.0
WGS84_F = 1 / 298.257223563
WGS84_E2 = WGS84_F * (2 - WGS84_F)
# spp_switches.py:43; only the To Kwa Wan archive has surveyed truth.
REF_LLA = (22.313095, 114.19142326, 3.0)
METRE_TOL = 1e-4
SCALAR_TOL = 1e-10
ROOT = Path(__file__).resolve().parents[1]
RUN12 = "run12_Corection_diff"
RUN14 = "run14_Sweep_s_m_TST"
M10 = ("LS_m10",) + tuple(f"LQLC_m10_s{s}" for s in (1, 2, 3, 5, 10))
REQUIRED = {
    RUN12: ("LS", "LQLC", "LS_sagnac", "LQLC_sagnac", "LQLC_rotate",
            "LQLC_sag_tropo", "LS_sag_tropo_iono", "LQLC_sag_tropo_iono"),
    RUN14: M10,
    "run20": ("LS", "LS_sig_w", "LQLC", "LQLC_sig_s", "LQLC_sig_w_s"),
    "run28": ("LS", "LQLC"),
}
SCALAR_METRICS = {"epochs", "conv_pct", "sats", "iters", "lat", "lon"}
SCATTER = ("h_spread", "h95_spread", "v_spread")
ACCURACY = ("hRMS", "h95", "vRMS", "biasE", "biasN", "biasU")


@dataclass(frozen=True)
class Fix:
    epoch: int
    xyz: tuple
    conv: bool
    nsat: float = 0.0
    iters: float = 0.0
    res_rms: float = 0.0
    res_max: float = 0.0


def lla_to_ecef(lat_deg, lon_deg, height):
    """WGS84 geodetic degrees/metres to ECEF metres."""
    lat, lon = math.radians(lat_deg), math.radians(lon_deg)
    n = WGS84_A / math.sqrt(1 - WGS84_E2 * math.sin(lat) ** 2)
    return ((n + height) * math.cos(lat) * math.cos(lon),
            (n + height) * math.cos(lat) * math.sin(lon),
            (n * (1 - WGS84_E2) + height) * math.sin(lat))


def ecef_to_lla(xyz):
    """Return geodetic latitude/longitude in radians and ellipsoidal height.

    Five iterations match spp_switches.py; its rounded e2 and the exact
    flattening above agree far below the required 0.1 mm tolerance.
    """
    x, y, z = xyz
    r = math.hypot(x, y)
    lon = math.atan2(y, x)
    if r == 0:
        if z == 0:
            raise ValueError("ECEF origin has no geodetic ENU frame")
        return math.copysign(math.pi / 2, z), lon, abs(z) - WGS84_A * (1 - WGS84_F)
    lat = math.atan2(z, r * (1 - WGS84_E2))
    for _ in range(5):
        n = WGS84_A / math.sqrt(1 - WGS84_E2 * math.sin(lat) ** 2)
        height = r / math.cos(lat) - n
        lat = math.atan2(z, r * (1 - WGS84_E2 * n / (n + height)))
    return lat, lon, height


def enu_matrix(lat, lon):
    """ECEF displacement to ENU rotation; angles are geodetic radians."""
    sl, cl = math.sin(lat), math.cos(lat)
    so, co = math.sin(lon), math.cos(lon)
    return ((-so, co, 0.0), (-sl * co, -sl * so, cl), (cl * co, cl * so, sl))


def ecef_to_enu(xyz, origin, rotation):
    delta = tuple(x - o for x, o in zip(xyz, origin))
    return tuple(math.fsum(a * b for a, b in zip(row, delta)) for row in rotation)


def enu_to_ecef(enu, origin, rotation):
    """Inverse rotation/translation, also used by the geometry tests."""
    return tuple(origin[i] + math.fsum(rotation[j][i] * enu[j] for j in range(3))
                 for i in range(3))


def mean(values):
    return math.fsum(values) / len(values)


def percentile95(values):
    """NumPy's default linear percentile: interpolate at 0.95 * (n - 1)."""
    ordered = sorted(values)
    index = 0.95 * (len(ordered) - 1)
    lo, hi = math.floor(index), math.ceil(index)
    return ordered[lo] + (index - lo) * (ordered[hi] - ordered[lo])


def score(fixes, reference=None):
    """Score exactly the supplied epochs, recentering each selected subset."""
    if not fixes:
        raise ValueError("cannot score an empty epoch selection")
    centre = tuple(mean([fix.xyz[i] for fix in fixes]) for i in range(3))
    lat, lon, height = ecef_to_lla(centre)
    rotation = enu_matrix(lat, lon)
    spread = [ecef_to_enu(fix.xyz, centre, rotation) for fix in fixes]
    horizontal = [math.hypot(e, n) for e, n, _ in spread]
    vertical = [u for _, _, u in spread]
    mean_u = mean(vertical)
    metrics = {
        "epochs": len(fixes),
        "conv_pct": 100 * sum(fix.conv for fix in fixes) / len(fixes),
        "sats": mean([fix.nsat for fix in fixes]),
        "iters": mean([fix.iters for fix in fixes]),
        "h_spread": math.sqrt(mean([h * h for h in horizontal])),
        "h95_spread": percentile95(horizontal),
        "v_spread": math.sqrt(mean([(u - mean_u) ** 2 for u in vertical])),
        "mean_h": height,
        "res_rms": mean([fix.res_rms for fix in fixes]),
        "res_max": mean([fix.res_max for fix in fixes]),
    }
    if reference is None:
        metrics.update(lat=math.degrees(lat), lon=math.degrees(lon))
    else:
        errors = [ecef_to_enu(fix.xyz, reference, rotation) for fix in fixes]
        horizontal = [math.hypot(e, n) for e, n, _ in errors]
        metrics.update(
            hRMS=math.sqrt(mean([h * h for h in horizontal])),
            h95=percentile95(horizontal),
            vRMS=math.sqrt(mean([u * u for _, _, u in errors])),
            biasE=mean([e for e, _, _ in errors]),
            biasN=mean([n for _, n, _ in errors]),
            biasU=mean([u for _, _, u in errors]),
        )
    return metrics


def finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"non-finite number {value!r}")
    return number


def read_fixes(path):
    fixes, seen = [], set()
    with path.open(newline="", encoding="utf-8") as stream:
        for line, row in enumerate(csv.DictReader(stream), 2):
            try:
                epoch = int(row["epoch"])
                if epoch in seen:
                    raise ValueError(f"duplicate epoch {epoch}")
                if row["conv"] not in ("True", "False"):
                    raise ValueError(f"invalid conv value {row['conv']!r}")
                fix = Fix(epoch, tuple(finite_float(row[k]) for k in ("x", "y", "z")),
                          row["conv"] == "True",
                          *(finite_float(row[k]) for k in ("nsat", "iters", "res_rms", "res_max")))
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{path}:{line}: {exc}") from exc
            seen.add(epoch)
            fixes.append(fix)
    if not fixes:
        raise ValueError(f"{path}: no epochs")
    return fixes


def common_converged(left, right):
    """Pairwise intersection by epoch ID, preserving each file's order."""
    epochs = {f.epoch for f in left if f.conv} & {f.epoch for f in right if f.conv}
    if not epochs:
        raise ValueError("no common-converged epochs")
    return ([f for f in left if f.epoch in epochs],
            [f for f in right if f.epoch in epochs])


def verify_folder(root, folder):
    path = root / folder
    with (path / "config.json").open(encoding="utf-8") as stream:
        configs = json.load(stream)
    missing = set(REQUIRED[folder]) - configs.keys()
    if missing:
        raise ValueError(f"{folder}/config.json: missing configurations {sorted(missing)}")
    with (path / "comparison.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    comparison = {row["config"]: row for row in rows}
    if len(comparison) != len(rows) or comparison.keys() != configs.keys():
        raise ValueError(f"{folder}: config.json and comparison.csv must have unique, matching configurations")
    reference = lla_to_ecef(*REF_LLA) if folder == RUN12 else None
    data, scores, failures = {}, {}, []
    max_metre_delta = 0.0
    checks = 0
    for name in configs:
        data[name] = read_fixes(path / f"out_{name}.csv")
        scores[name] = score(data[name], reference)
        for metric, actual in scores[name].items():
            # Other sites have legacy accuracy fields against the wrong site.
            # Optional lat/lon exist only in precision-only comparison schemas.
            if metric in ("lat", "lon") and metric not in comparison[name]:
                continue
            try:
                expected = finite_float(comparison[name][metric])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{folder}/comparison.csv: {name}.{metric}: {exc}") from exc
            delta = abs(actual - expected)
            tolerance = SCALAR_TOL if metric in SCALAR_METRICS else METRE_TOL
            if metric == "epochs":
                tolerance = 0.0
            if metric not in SCALAR_METRICS:
                max_metre_delta = max(max_metre_delta, delta)
            checks += 1
            if (metric == "epochs" and delta != 0) or (metric != "epochs" and delta >= tolerance):
                failures.append((folder, name, metric, f"{actual:.17g}",
                                 f"{expected:.17g}", f"{delta:.17g}", f"{tolerance:g}"))
    return configs, data, scores, failures, checks, max_metre_delta


def table(headers, rows):
    print("| " + " | ".join(headers) + " |")
    print("| " + " | ".join("---" for _ in headers) + " |")
    for row in rows:
        print("| " + " | ".join(f"{v:.6f}" if isinstance(v, float) else str(v) for v in row) + " |")
    print()


def scatter_table(rows, with_scale=False):
    headers = ["Configuration", "Selection"] + (["s (m)"] if with_scale else [])
    headers += ["Epochs", "conv_pct (%)", *(f"{m} (m)" for m in SCATTER)]
    table(headers, [prefix + [metrics["epochs"], metrics["conv_pct"],
                             *(metrics[m] for m in SCATTER)] for prefix, metrics in rows])


def print_summary(archives):
    print("# Archived GNSS Run Verification\n")
    print("ENU axes and metrics follow spp_switches.py:score. Scatter is centered on each selected "
          "subset's own ECEF mean; v_spread is population standard deviation. "
          "h95 uses linear percentile interpolation.\n")
    print(f"## {RUN12} — To Kwa Wan — Accuracy vs Surveyed Truth\n")
    print(f"REF_LLA = {REF_LLA} (degrees, degrees, ellipsoidal metres). "
          "Offsets are from surveyed truth, rotated using each solution's mean ENU axes.\n")
    _, _, scores, *_ = archives[RUN12]
    table(["Configuration", "Epochs", "conv_pct (%)", *(f"{m} (m)" for m in ACCURACY)],
          [[name, metrics["epochs"], metrics["conv_pct"], *(metrics[m] for m in ACCURACY)]
           for name, metrics in scores.items()])

    print(f"## {RUN14} — Tsim Sha Tsui — Scatter Around Mean (No Ground Truth)\n")
    _, data, scores, *_ = archives[RUN14]
    scatter_table([([name, "all epochs"], scores[name]) for name in M10])
    print("Common-converged selections are pairwise LS/LQLC intersections by epoch ID. "
          "Both members use identical epochs; each is recentered separately.\n")
    paired = []
    for name in M10[1:]:
        left, right = common_converged(data[M10[0]], data[name])
        selection = f"common-converged with {name}"
        paired.extend([([M10[0], selection], score(left)), ([name, selection], score(right))])
    scatter_table(paired)

    print("## run20 — Elevation/constellation weighted prior — Scatter Around Mean (No Ground Truth)\n")
    _, _, scores, *_ = archives["run20"]
    scatter_table([([name, "all epochs"], scores[name]) for name in REQUIRED["run20"]])

    print("## run28 — Sai Sha open sky — Scatter Around Mean (No Ground Truth)\n")
    configs, data, scores, *_ = archives["run28"]
    rows = []
    for name in REQUIRED["run28"]:
        scale = finite_float(configs[name]["s"])
        rows.extend([([name, "all epochs", scale], scores[name]),
                     ([name, "converged only", scale], score([f for f in data[name] if f.conv]))])
    scatter_table(rows, with_scale=True)
    print("Convergence percentages describe the selection in each row; original rates appear in all-epoch rows. "
          "Run20/run28 legacy accuracy columns reference another site and are excluded. "
          "Only run12 has surveyed-truth accuracy.\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="project/archive root (default: script's project)")
    args = parser.parse_args(argv)
    try:
        archives = {folder: verify_folder(args.root, folder) for folder in REQUIRED}
        print_summary(archives)
        failures = [failure for archive in archives.values() for failure in archive[3]]
        if failures:
            print("## Verification FAILED\n")
            table(["Folder", "Configuration", "Metric", "Recomputed", "comparison.csv", "Absolute delta", "Tolerance"], failures)
            return 1
        checks = sum(archive[4] for archive in archives.values())
        configs = sum(len(archive[0]) for archive in archives.values())
        max_delta = max(archive[5] for archive in archives.values())
        print(f"Verification PASS: {checks} metrics across {configs} configurations match comparison.csv "
              f"(all dimensional deltas < {METRE_TOL:g} m; maximum {max_delta:.9g} m). "
              f"Counts match exactly; other scalar deltas < {SCALAR_TOL:g}. "
              "All run14 masks are checked; the tables show mask 10 degrees. "
              "Filtered subsets have no archived comparison rows.\n")
        return 0
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        print(f"Verification FAILED: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
