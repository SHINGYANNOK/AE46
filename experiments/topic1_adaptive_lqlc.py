"""Snapshot GPS+Galileo experiment; Python stdlib only (also python3 -S).

Corrections and Jacobian follow spp_switches.py, recomputed at every step.
sigma_i follows spp_noise.sigma_rel: sqrt((1 + 1/sin(el))/2), clamped
at 5 degrees, dimensionless and normalized to GPS at zenith. As in that
file, a scale multiplier is numerically in metres. No leverage correction.

The clean branch uses s_clean=infinity: the exact WLS limit of log-cosh.
The contaminated branch tries the stated scales in order, accepting only
converged fits with acceptable *absolute*, unrenormalized weight covariance.
No truth coordinates, injected satellite identities or clean fixes enter a fit.
Clean WLS is used only for scoring; these are sensitivity, not accuracy tests.
"""

import argparse
import csv
from dataclasses import dataclass, replace
import math
from pathlib import Path
import time

C = 299792458.0
OMEGA_E = 7.2921151467e-5
MAX_ITER, TOL, MASK_DEG = 60, 1e-3, 10.0
Z_THRESH, S_CLEAN, VDOP_CAP = 6.0, math.inf, 3.0
SCALES = (0.5, 1.0, 1.5, 2.5, 5.0, 10.0)
ESTIMATORS = ("LS", "WLS", "LQLC_s0.3", "LQLC_s1.0", "Huber_W",
              "Adaptive_GG_LQLC")
SCENARIOS = ("S0 Clean Open Sky", "S1 Single-Sat Multipath (+20 m)",
             "S2 Severe Single-Sat NLOS (+50 m)",
             "S3 Two-Sat Urban Multipath (+25 m & +40 m)")
DEFAULT_DATA = Path(__file__).resolve().parents[1] / "data_saisa.csv"


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def solve_linear(matrix, rhs):
    """Gaussian elimination with partial pivoting; inputs are not modified."""
    n = len(rhs)
    a = [list(row) + [v] for row, v in zip(matrix, rhs)]
    for k in range(n):
        pivot = max(range(k, n), key=lambda i: abs(a[i][k]))
        if abs(a[pivot][k]) < 1e-14:
            raise ValueError("Singular normal matrix")
        a[k], a[pivot] = a[pivot], a[k]
        row = a[k]
        for i in range(k + 1, n):
            target = a[i]
            factor = target[k] / row[k]
            for j in range(k + 1, n + 1):
                target[j] -= factor * row[j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (a[i][n] - sum(a[i][j] * x[j] for j in range(i + 1, n))) / a[i][i]
    return x


def normal_matrix(rows, weights):
    n = len(rows[0])
    a = [[0.0] * n for _ in range(n)]
    for h, w in zip(rows, weights):
        for j in range(n):
            wh = w * h[j]
            for k in range(j, n):
                a[j][k] += wh * h[k]
    for j in range(n):
        for k in range(j):
            a[j][k] = a[k][j]
    return a


def ecef_to_lla(p):
    a, e2 = 6378137.0, 6.69437999014e-3
    x, y, z = p[:3]
    lon, r = math.atan2(y, x), math.hypot(x, y)
    lat = math.atan2(z, r * (1 - e2))
    # The origin is only a bootstrap guess; the correction models are disabled.
    if r == 0:
        return math.copysign(math.pi / 2, z), lon, abs(z) - a * math.sqrt(1 - e2)
    for _ in range(5):
        radius = a / math.sqrt(1 - e2 * math.sin(lat) ** 2)
        height = r / math.cos(lat) - radius
        lat = math.atan2(z, r * (1 - e2 * radius / (radius + height)))
    return lat, lon, height


def lla_to_ecef(lat_deg, lon_deg, height):
    lat, lon = math.radians(lat_deg), math.radians(lon_deg)
    e2 = 6.69437999014e-3
    radius = 6378137.0 / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    return ((radius + height) * math.cos(lat) * math.cos(lon),
            (radius + height) * math.cos(lat) * math.sin(lon),
            (radius * (1 - e2) + height) * math.sin(lat))


def enu_matrix(lat, lon):
    sl, cl, so, co = math.sin(lat), math.cos(lat), math.sin(lon), math.cos(lon)
    return ((-so, co, 0.0), (-sl * co, -sl * so, cl), (cl * co, cl * so, sl))


def sigma_i(el):
    """Exact GPS/Galileo convention from spp_noise.py, including normalization."""
    return math.sqrt((1 + 1 / math.sin(max(el, math.radians(5)))) / 2)


def lqlc_weight(y, scale):
    x = abs(y) / (2 * scale)
    return 1.0 if x < 1e-8 else math.tanh(x) / x


def tropo_saastamoinen(el, lat, height):
    if not -100.0 < height < 1e4:
        return 0.0
    h = max(height, 0.0)
    pres = 1013.25 * (1 - 2.2557e-5 * h) ** 5.2568
    temp = 15.0 - 6.5e-3 * h + 273.16
    e = 6.108 * 0.7 * math.exp((17.15 * temp - 4684.0) / (temp - 38.45))
    zhd = 0.0022768 * pres / (1 - 0.00266 * math.cos(2 * lat) - 0.00028 * h / 1e3)
    zwd = 0.002277 * (1255.0 / temp + 0.05) * e
    return (zhd + zwd) / math.sin(max(el, math.radians(1)))


def iono_klobuchar(el, az, lat, lon, tow):
    elevation = el / math.pi
    psi = 0.0137 / (elevation + 0.11) - 0.022
    phi = max(-0.416, min(0.416, lat / math.pi + psi * math.cos(az)))
    lam = lon / math.pi + psi * math.sin(az) / math.cos(phi * math.pi)
    phi += 0.064 * math.cos((lam - 1.617) * math.pi)
    local_time = (43200.0 * lam + tow) % 86400.0
    amp = max(((0.1192e-6 * phi - 0.5961e-7) * phi - 0.7451e-8) * phi + 0.1118e-7, 0.0)
    period = max(((0.1049e7 * phi - 0.1311e6) * phi - 0.2294e6) * phi + 0.1167e6, 72000.0)
    x = 2 * math.pi * (local_time - 50400.0) / period
    delay = 5e-9 + amp * (1 - x * x / 2 + x ** 4 / 24) if abs(x) < 1.57 else 5e-9
    return C * (1 + 16 * (0.53 - elevation) ** 3) * delay


@dataclass(frozen=True)
class Epoch:
    number: int
    tow: float
    # (sat_x, sat_y, sat_z, constellation); preserve CSV row order.
    satellites: tuple
    ranges: tuple


def load_epochs(path=DEFAULT_DATA):
    groups = {}
    with open(path, newline="") as stream:
        for row in csv.DictReader(stream):
            system = int(row["sat_const"])
            if system not in (1, 8):
                continue
            number = int(row["epoch"])
            tow, sats, ranges = groups.setdefault(number, (float(row["tow"]), [], []))
            sats.append(tuple(float(row[key]) for key in ("sat_x", "sat_y", "sat_z")) + (system,))
            ranges.append(float(row["cor_pseudo"]))
    return [Epoch(ep, tow, tuple(sats), tuple(ranges))
            for ep, (tow, sats, ranges) in sorted(groups.items())]


def inject(epoch, scenario):
    """S1/S2 rotate over all GPS+GAL rows before masking, as epoch % n_sat.

    S3 uses that same first row and the next cyclic row for which each system
    still has a clean row. No elevation, residual or clean fix informs selection.
    An injected satellite below the mask consequently has no influence.
    """
    if scenario == 0:
        return epoch
    n = len(epoch.ranges)
    first = epoch.number % n
    changes = {first: 20.0 if scenario == 1 else 50.0}
    if scenario == 3:
        changes = {first: 25.0}
        for offset in range(1, n):
            second = (first + offset) % n
            if all(any(i not in (first, second) and sat[3] == system
                       for i, sat in enumerate(epoch.satellites)) for system in (1, 8)):
                changes[second] = 40.0
                break
        else:
            raise ValueError("S3 cannot leave a clean satellite in each constellation")
    return replace(epoch, ranges=tuple(r + changes.get(i, 0) for i, r in enumerate(epoch.ranges)))


def terms(epoch, theta):
    """Current-position mask, corrections, LOS rows, residuals and noise scales."""
    rx = theta[:3]
    have_pos = math.hypot(*rx) > 6e6
    if have_pos:
        lat, lon, height = ecef_to_lla(rx)
        rotation = enu_matrix(lat, lon)
    systems = sorted({sat[3] for sat in epoch.satellites})
    columns = {system: 3 + k for k, system in enumerate(systems)}
    rows, residuals, sigmas = [], [], []
    for sat, observed in zip(epoch.satellites, epoch.ranges):
        dx, dy, dz = sat[0] - rx[0], sat[1] - rx[1], sat[2] - rx[2]
        distance = math.hypot(dx, dy, dz)
        correction, sig = 0.0, 1.0
        if have_pos:
            east, north, up = (r[0] * dx + r[1] * dy + r[2] * dz for r in rotation)
            el = math.atan2(up, math.hypot(east, north))
            if el < math.radians(MASK_DEG):
                continue
            az = math.atan2(east, north) % (2 * math.pi)
            correction = (OMEGA_E / C * (sat[0] * rx[1] - sat[1] * rx[0])
                          + tropo_saastamoinen(el, lat, height)
                          + iono_klobuchar(el, az, lat, lon, epoch.tow))
            # GPS L1 and Galileo E1 have identical frequencies.
            sig = sigma_i(el)
        row = [-dx / distance, -dy / distance, -dz / distance] + [0.0] * len(systems)
        row[columns[sat[3]]] = 1.0
        rows.append(row)
        residuals.append(observed - (distance + theta[columns[sat[3]]] + correction))
        sigmas.append(sig)
    return rows, residuals, sigmas


def weights_for(residuals, sigmas, mode, scale=1.0):
    if mode == "LS":
        return [1.0] * len(residuals)
    if mode == "LQLC":
        return [lqlc_weight(y, scale) for y in residuals]
    prior = [1 / (s * s) for s in sigmas]
    if mode == "WLS":
        return prior
    if mode == "Huber":
        return [w * min(1.0, 1.345 * s / max(abs(y), 1e-30))
                for w, s, y in zip(prior, sigmas, residuals)]
    if mode == "Weighted_LQLC":
        return [w * lqlc_weight(y, scale * s) for w, s, y in zip(prior, sigmas, residuals)]
    raise ValueError("Unknown mode: " + mode)


def logcosh(x):
    x = abs(x)
    return x + math.log1p(math.exp(-2 * x)) - math.log(2)


def accelerated_lqlc_step(rows, y, sigmas, scale, rhs):
    """Damped Newton acceleration of the same weighted log-cosh objective.

    The gradient is H' W y with exactly the specified LQLC weights. Its
    derivative uses sech^2; a tiny positive curvature floor prevents singular
    early steps. Backtracking on the current linearized objective ensures
    descent. Final covariance still uses W, never these curvature weights.
    """
    curvature = [(max(1 - math.tanh(yi / (2 * scale * s)) ** 2, 1e-5)) / (s * s)
                 for yi, s in zip(y, sigmas)]
    step = solve_linear(normal_matrix(rows, curvature), rhs)
    projected = [dot(h, step) for h in rows]
    before = sum(logcosh(yi / (2 * scale * s)) for yi, s in zip(y, sigmas))
    fraction = 1.0
    for _ in range(30):
        after = sum(logcosh((yi - fraction * p) / (2 * scale * s))
                    for yi, p, s in zip(y, projected, sigmas))
        if after <= before:
            return [fraction * d for d in step]
        fraction *= 0.5
    raise ValueError("Log-cosh line search failed")


def vdop(rows, weights, rx):
    """sqrt(Q_enu[Up,Up]), including all clock nuisance columns.

    Computing u^T (H^T W H)^-1 u by one solve is exactly the vertical
    diagonal of the rotated covariance; no residual-variance rescaling.
    """
    lat, lon, _ = ecef_to_lla(rx)
    up = list(enu_matrix(lat, lon)[2]) + [0.0] * (len(rows[0]) - 3)
    return math.sqrt(max(0.0, dot(up, solve_linear(normal_matrix(rows, weights), up))))


@dataclass
class Fit:
    theta: list
    converged: bool
    iterations: int
    rows: list
    residuals: list
    sigmas: list
    weights: list
    vdop: float
    scale: float = math.inf
    z_max: float = 0.0


def solve_epoch(epoch, theta0, mode="LS", scale=1.0):
    """Up to 60 steps; robust modes receive an already solved LS/WLS seed.

    Fixed-scale LQLC and Huber use ordinary IRLS. Weighted LQLC accelerates
    the identical score equation with damped Newton; it must also pass the
    undamped IRLS step tolerance before being declared converged.
    """
    n = 3 + len({sat[3] for sat in epoch.satellites})
    theta = list(theta0) if len(theta0) == n else list(theta0[:3]) + [0.0] * (n - 3)
    converged = False
    for iteration in range(MAX_ITER):
        rows, y, sigmas = terms(epoch, theta)
        if len(rows) <= n:
            return None
        w = weights_for(y, sigmas, mode, scale)
        rhs = [sum(h[j] * wi * yi for h, wi, yi in zip(rows, w, y)) for j in range(n)]
        try:
            if mode == "Weighted_LQLC":
                step = accelerated_lqlc_step(rows, y, sigmas, scale, rhs)
            else:
                step = solve_linear(normal_matrix(rows, w), rhs)
        except ValueError:
            return None
        theta = [t + d for t, d in zip(theta, step)]
        if math.hypot(*step[:3]) < TOL:
            if mode == "Weighted_LQLC":
                check_step = solve_linear(normal_matrix(rows, w), rhs)
                if math.hypot(*check_step[:3]) >= TOL:
                    continue
            converged = True
            break
    rows, y, sigmas = terms(epoch, theta)
    w = weights_for(y, sigmas, mode, scale)
    try:
        vertical = vdop(rows, w, theta[:3])
    except ValueError:
        return None
    return Fit(theta, converged, iteration + 1, rows, y, sigmas, w, vertical, scale)


def adaptive_epoch(epoch, baseline, z_thresh=Z_THRESH, vdop_cap=VDOP_CAP):
    if baseline is None or not baseline.converged:
        return baseline
    z_max = max(abs(y) / s for y, s in zip(baseline.residuals, baseline.sigmas))
    if z_max <= z_thresh:
        return replace(baseline, scale=S_CLEAN, z_max=z_max)
    for scale in SCALES:
        candidate = solve_epoch(epoch, baseline.theta, "Weighted_LQLC", scale)
        if candidate is not None and candidate.converged and candidate.vdop / baseline.vdop <= vdop_cap:
            return replace(candidate, z_max=z_max)
    return replace(baseline, scale=S_CLEAN, z_max=z_max)


def run_scenario(epochs, scenario):
    results = {name: [] for name in ESTIMATORS}
    elapsed = {name: 0.0 for name in ESTIMATORS}
    starts = {name: [0.0, 0.0, 0.0] for name in ("LS", "WLS")}
    for original in epochs:
        epoch = inject(original, scenario)
        for name in ("LS", "WLS"):
            start = time.perf_counter()
            fit = solve_epoch(epoch, starts[name], name)
            elapsed[name] += time.perf_counter() - start
            results[name].append(fit)
            if fit is not None and fit.converged:
                starts[name] = fit.theta
        for name, mode, scale, seed in (
                ("LQLC_s0.3", "LQLC", 0.3, "LS"),
                ("LQLC_s1.0", "LQLC", 1.0, "LS"),
                ("Huber_W", "Huber", 1.0, "WLS")):
            baseline = results[seed][-1]
            start = time.perf_counter()
            fit = solve_epoch(epoch, baseline.theta, mode, scale) if baseline else None
            elapsed[name] += time.perf_counter() - start
            results[name].append(fit)
        start = time.perf_counter()
        results["Adaptive_GG_LQLC"].append(adaptive_epoch(epoch, results["WLS"][-1]))
        elapsed["Adaptive_GG_LQLC"] += time.perf_counter() - start
    # Report full estimator cost, including its LS/WLS initialization.
    for name, seed in (("LQLC_s0.3", "LS"), ("LQLC_s1.0", "LS"),
                       ("Huber_W", "WLS"), ("Adaptive_GG_LQLC", "WLS")):
        elapsed[name] += elapsed[seed]
    return results, {name: 1000 * value / len(epochs) for name, value in elapsed.items()}


def percentile(values, fraction):
    ordered = sorted(values)
    index = (len(ordered) - 1) * fraction
    low = int(index)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (index - low) * (ordered[high] - ordered[low])


def score(fits, clean_wls, baseline_wls):
    """Include finite nonconverged outputs, like spp_switches.score.

    Missing outputs remain in conv_pct's denominator and are counted explicitly.
    Jump is the largest 3-D displacement between consecutive available epochs.
    """
    valid = [f for f in fits if f is not None]
    if not valid:
        raise ValueError("No solutions to score")
    mean = [sum(f.theta[j] for f in valid) / len(valid) for j in range(3)]
    rotation = enu_matrix(*ecef_to_lla(mean)[:2])
    centered = [[dot(r, [f.theta[j] - mean[j] for j in range(3)]) for r in rotation] for f in valid]
    differences = [[dot(r, [f.theta[j] - ref.theta[j] for j in range(3)]) for r in rotation]
                   for f, ref in zip(fits, clean_wls) if f is not None and ref is not None]
    horizontal = [math.hypot(e[0], e[1]) for e in differences]
    pairs = [(a, b) for a, b in zip(fits, fits[1:]) if a is not None and b is not None]
    ratios = [f.vdop / b.vdop for f, b in zip(fits, baseline_wls) if f is not None and b is not None]
    return dict(conv_pct=100 * sum(f.converged for f in valid) / len(fits), missing=len(fits) - len(valid),
                h_spread=math.sqrt(sum(e[0] ** 2 + e[1] ** 2 for e in centered) / len(valid)),
                v_spread=math.sqrt(sum(e[2] ** 2 for e in centered) / len(valid)),
                VDOP_ratio=sum(ratios) / len(ratios),
                hRMSE_vs_clean_WLS=math.sqrt(sum(h * h for h in horizontal) / len(horizontal)),
                vRMSE_vs_clean_WLS=math.sqrt(sum(e[2] ** 2 for e in differences) / len(differences)),
                h95_vs_clean_WLS=percentile(horizontal, 0.95),
                max_jump_m=max((math.dist(a.theta[:3], b.theta[:3]) for a, b in pairs), default=0.0))


def benchmark(epochs, scenarios=(0, 1, 2, 3)):
    all_results, summaries = {}, {}
    for scenario in dict.fromkeys((0,) + tuple(scenarios)):
        results, timings = run_scenario(epochs, scenario)
        all_results[scenario] = results
        summaries[scenario] = {name: dict(score(fits, all_results[0]["WLS"], results["WLS"]),
                                          ms_per_epoch=timings[name])
                               for name, fits in results.items()}
    return all_results, summaries


def print_tables(summaries):
    print("GPS+Galileo; 10 deg mask; sigma_rel from spp_noise.py; no leverage correction.")
    print(f"z_thresh={Z_THRESH:g}; s_clean=infinity (exact WLS); vdop_cap={VDOP_CAP:g}; scales={SCALES}.")
    print("S1/S2: epoch % n_sat before masking. S3: next cyclic eligible row; each constellation retains a clean row.")
    print("Metres except conv_pct (%), VDOP_ratio and ms/epoch. Ratios use same-scenario WLS.")
    print("Finite nonconverged fixes are included; missing reports absent fits. Errors reference clean WLS, not truth.\n")
    for scenario, summary in summaries.items():
        print(SCENARIOS[scenario] + "\n")
        keys = (("conv_pct", "h_spread", "v_spread", "VDOP_ratio", "ms_per_epoch", "missing")
                if scenario == 0 else ("conv_pct", "hRMSE_vs_clean_WLS", "vRMSE_vs_clean_WLS",
                                       "h95_vs_clean_WLS", "max_jump_m", "missing"))
        print("| Estimator | " + " | ".join("ms/epoch" if k == "ms_per_epoch" else k for k in keys) + " |")
        print("|---|" + "---:|" * len(keys))
        for name in ESTIMATORS:
            print("| " + name + " | " + " | ".join(f"{summary[name][k]:.3f}" for k in keys) + " |")
        print()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", nargs="?", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    start = time.perf_counter()
    epochs = load_epochs(args.data)
    _, summaries = benchmark(epochs)
    print(f"Epochs: {len(epochs)}; benchmark wall time: {time.perf_counter() - start:.3f} s\n")
    print_tables(summaries)


if __name__ == "__main__":
    main()
