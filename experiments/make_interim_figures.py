#!/usr/bin/env python3
"""Recompute verified metrics and write three report-ready vector SVGs.

Run from any directory with python3 -S /path/to/experiments/make_interim_figures.py.
Only Python's standard library is used. Archives and solvers are read-only.
Labels show three decimals; SVG metadata retains full-precision source values.
"""

import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from experiments import topic1_adaptive_lqlc as model
from verification import verify_runs as verify

NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
INK, MUTED, GRID = "#18212b", "#485260", "#dce1e6"
FIXED, ADAPTIVE = "#65758a", "#007c78"
HORIZONTAL, VERTICAL = "#2166ac", "#b35806"


class SVG:
    def __init__(self, title, description, width, height, metadata):
        self.root = ET.Element(f"{{{NS}}}svg", {
            "width": "7.16in", "height": f"{7.16 * height / width:.4f}in",
            "viewBox": f"0 0 {width} {height}", "role": "img",
            "aria-labelledby": "title description",
            "font-family": "Times New Roman, Liberation Serif, Times, serif",
            "font-size": "18", "fill": INK,
        })
        self.add("title", {"id": "title"}, title)
        self.add("desc", {"id": "description"}, description)
        self.add("metadata", {}, json.dumps(metadata, sort_keys=True, allow_nan=False))
        self.add("rect", {"width": width, "height": height, "fill": "white"})

    def add(self, tag, attrs, text=None):
        element = ET.SubElement(self.root, f"{{{NS}}}{tag}",
                                {k: str(v) for k, v in attrs.items()})
        element.text = text
        return element

    def text(self, x, y, text, size=18, anchor="start", bold=False, color=INK):
        self.add("text", {"x": x, "y": y, "font-size": size,
                          "text-anchor": anchor, "fill": color,
                          "font-weight": "bold" if bold else "normal"}, text)

    def line(self, x1, y1, x2, y2, color=GRID):
        self.add("line", {"x1": x1, "y1": y1, "x2": x2, "y2": y2,
                          "stroke": color, "stroke-width": 1})

    def key(self, x, y, color, label):
        self.add("rect", {"x": x, "y": y - 12, "width": 18,
                          "height": 12, "fill": color})
        self.text(x + 27, y, label)

    def bar(self, x, y, width, value, color):
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid bar value: {value}")
        self.add("rect", {"x": x, "y": y, "width": width, "height": 14,
                          "fill": color, "data-value": repr(value)})

    def save(self, filename):
        path = ROOT / "figures" / filename
        path.parent.mkdir(exist_ok=True)
        ET.indent(self.root)
        ET.ElementTree(self.root).write(path, encoding="utf-8", xml_declaration=True)
        print(f"Wrote {path.relative_to(ROOT)} ({path.stat().st_size} bytes)")


def axis(svg, x, top, bottom, width, limit):
    """Zero-based linear scale; reserve a separate column for value labels."""
    for fraction in (0, 0.5, 1):
        xx = x + fraction * width
        svg.line(xx, top, xx, bottom)
        svg.text(xx, bottom + 23, f"{fraction * limit:g}", anchor="middle", color=MUTED)
    svg.line(x, bottom, x + width, bottom, MUTED)


def scale_limit(values):
    maximum = max(values)
    step = 10 ** math.floor(math.log10(maximum))
    return math.ceil(maximum / step) * step


def benchmark_figure(summary, scenario, filename):
    clean = scenario == 0
    columns = (("Vertical scatter, v_spread (m)", "v_spread"), ("Convergence (%)", "conv_pct")) if clean else (
        ("Horizontal RMSE (m)", "hRMSE_vs_clean_WLS"),
        ("Vertical RMSE (m)", "vRMSE_vs_clean_WLS"), ("Convergence (%)", "conv_pct"))
    width = 1000 if clean else 1160
    title = ("S0 Sai Sha Clean Open Sky: vertical geometry guard" if clean else
             "S2 Sai Sha +50 m NLOS: estimator comparison")
    description = ("All six estimators, 598 epochs, GPS+Galileo, 10 degree mask. "
                   "All finite outputs included, including nonconverged fixes. "
                   "RMSE references same-epoch clean WLS, not surveyed truth. "
                   "Labels rounded to three decimals; exact values in metadata and data-value attributes.")
    metrics = {name: {key: summary[name][key] for _, key in columns}
               for name in model.ESTIMATORS}
    svg = SVG(title, description, width, 510, {"scenario": scenario, "metrics": metrics,
              "data": "data_saisa.csv", "epochs": 598, "reference": "clean WLS, not truth"})
    svg.text(32, 34, title, size=24, bold=True)
    svg.text(32, 63, "598 epochs · GPS + Galileo · 10° mask · all finite outputs", color=MUTED)
    svg.key(32, 95, FIXED, "Fixed estimators")
    svg.key(250, 95, ADAPTIVE, "Adaptive geometry-guarded LQLC")
    svg.text(32, 135, "Estimator", bold=True)
    left, right = 250, width - 32
    column_width = (right - left) / len(columns)
    for i, (label, key) in enumerate(columns):
        x = left + i * column_width + 12
        bar_width = column_width - 105
        value_x = left + (i + 1) * column_width - 12
        svg.text(x, 135, label, bold=True)
        values = [summary[name][key] for name in model.ESTIMATORS]
        limit = 100 if key == "conv_pct" else scale_limit(values)
        axis(svg, x, 151, 423, bar_width, limit)
        for j, (name, value) in enumerate(zip(model.ESTIMATORS, values)):
            y = 176 + j * 44
            color = ADAPTIVE if name == "Adaptive_GG_LQLC" else FIXED
            svg.bar(x, y - 13, bar_width * value / limit, value, color)
            svg.text(value_x, y, f"{value:.3f}", anchor="end", color=color)
    for j, name in enumerate(model.ESTIMATORS):
        svg.text(32, 176 + j * 44, name, bold=name == "Adaptive_GG_LQLC")
    svg.text(32, 477, "Vertical scatter = population standard deviation about each estimator’s own mean."
             if clean else "RMSE vs same-epoch S0 clean WLS: injection sensitivity; no surveyed ground truth.")
    svg.text(32, 502, "Labels: 3 decimals; full precision embedded. Convergence denominator: all 598 epochs.", color=MUTED)
    svg.save(filename)


def archived_figure(archives):
    # Use the corrected LS/LQLC pair, keeping correction models identical.
    accuracy_names = ("LS_sag_tropo_iono", "LQLC_sag_tropo_iono")
    accuracy = [archives[verify.RUN12][2][name] for name in accuracy_names]
    scatter_sources = ((verify.RUN14, "LS_m10"), (verify.RUN14, "LQLC_m10_s1"),
                       ("run20", "LS"), ("run20", "LQLC_sig_w_s"))
    scatter = [archives[folder][2][name] for folder, name in scatter_sources]
    svg = SVG("Archived environments: accuracy and scatter",
              "Panel A: To Kwa Wan run12 surveyed accuracy with identical corrections. "
              "Panel B: Tsim Sha Tsui run14/run20 scatter without ground truth. "
              "All archived epochs, including nonconverged outputs; masks differ between runs. "
              "Horizontal bars blue, vertical bars orange; labels rounded to three decimals.",
              1000, 850, {
                  "run12_accuracy": dict(zip(accuracy_names, accuracy)),
                  "TST_scatter": {f"{folder}/{name}": metrics for (folder, name), metrics
                                  in zip(scatter_sources, scatter)},
                  "configs": {folder: archives[folder][0] for folder in
                              (verify.RUN12, verify.RUN14, "run20")},
                  "selection": "all archived epochs, including nonconverged outputs",
              })
    svg.text(32, 34, "(A) run12 To Kwa Wan: True Surveyed Accuracy", size=24, bold=True)
    svg.text(32, 64, "Sagnac + tropo + iono for both · mask 5° · LQLC s = 5 m · 6693 epochs", color=MUTED)
    svg.key(32, 96, HORIZONTAL, "Horizontal: hRMS")
    svg.key(300, 96, VERTICAL, "Vertical: vRMS")
    svg.text(954, 96, "RMSE (m)", anchor="end", bold=True)

    def paired_bars(rows, labels, keys, first_y, spacing, bottom):
        x, bar_width, value_x = 470, 390, 954
        limit = scale_limit([row[key] for row in rows for key in keys])
        axis(svg, x, first_y - 25, bottom, bar_width, limit)
        for i, (row, (label, detail)) in enumerate(zip(rows, labels)):
            y = first_y + spacing * i
            svg.text(32, y, label, bold=True)
            svg.text(32, y + 24, detail, color=MUTED)
            for offset, key, color in ((-17, keys[0], HORIZONTAL), (5, keys[1], VERTICAL)):
                value = row[key]
                svg.bar(x, y + offset, bar_width * value / limit, value, color)
                svg.text(value_x, y + offset + 13, f"{value:.3f}", anchor="end", color=color)

    paired_bars(accuracy, [("LS", "Convergence: 100.000%"),
                           ("LQLC", "Convergence: 100.000%")],
                ("hRMS", "vRMS"), 146, 72, 262)
    svg.text(32, 310, "Reference: surveyed REF_LLA = (22.313095°, 114.19142326°, 3.0 m).", color=MUTED)
    svg.line(32, 332, 968, 332)
    svg.text(32, 370, "(B) run14 / run20 TST: Scatter, No Ground Truth", size=24, bold=True)
    svg.text(32, 400, "3861 epochs per configuration · all archived outputs, including nonconverged fixes", color=MUTED)
    svg.key(32, 432, HORIZONTAL, "Horizontal: h_spread (RMS)")
    svg.key(385, 432, VERTICAL, "Vertical: v_spread (SD)")
    svg.text(954, 432, "Scatter (m)", anchor="end", bold=True)
    labels = [
        ("run14: LS", "Mask 10°"),
        ("run14: LQLC s = 1 m", "Mask 10°"),
        ("run20: LS", "Mask 15°"),
        ("run20: LQLC_sig_w_s", "Mask 15° · s multiplier = 0.3 m"),
    ]
    labels = [(label, f"{detail} · conv {row['conv_pct']:.3f}%")
              for (label, detail), row in zip(labels, scatter)]
    paired_bars(scatter, labels, ("h_spread", "v_spread"), 483, 70, 740)
    svg.text(32, 794, "Scatter is centered on each configuration’s own mean; it does not measure position bias.")
    svg.text(32, 822, "Separate LS baselines retain each run’s mask. Labels: 3 decimals; full precision embedded.", color=MUTED)
    svg.save("fig3_archived_environments.svg")


def main():
    archives = {folder: verify.verify_folder(ROOT, folder) for folder in verify.REQUIRED}
    failures = [failure for archive in archives.values() for failure in archive[3]]
    if failures:
        raise ValueError(f"Archive verification failed: {failures}")
    print(f"Archive verification PASS: {sum(a[4] for a in archives.values())} metrics")
    epochs = model.load_epochs()
    _, summaries = model.benchmark(epochs, scenarios=(0, 2))
    model.print_tables(summaries)
    benchmark_figure(summaries[0], 0, "fig1_s0_opensky_vertical_guard.svg")
    benchmark_figure(summaries[2], 2, "fig2_s2_nlos_comparison.svg")
    archived_figure(archives)


if __name__ == "__main__":
    main()
