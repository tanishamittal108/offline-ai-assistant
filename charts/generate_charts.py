#!/usr/bin/env python3
"""
charts/generate_charts.py
============================
Reads the CSVs produced by the benchmark scripts in benchmarks/ and
generates the comparison charts requested in PHASE 1 and PHASE 4:
    - Tokens Per Second (TPS) by model
    - Total latency by model
    - Peak RAM usage by model
    - GPU memory usage by model (if GPU data is present)
    - Temperature consistency chart (PHASE 3)
    - JSON reliability chart (PHASE 2)

All charts are saved as PNG files into results/charts/, and are also
referenced directly by report/build_report.py when assembling the
final Word document, so this script should be run AFTER the benchmark
scripts and BEFORE the report generator.

Run:
    python -m charts.generate_charts
"""

from __future__ import annotations

import csv
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")  # headless rendering, no display needed
import matplotlib.pyplot as plt
import numpy as np

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
CHARTS_DIR = os.path.join(RESULTS_DIR, "charts")

PHASE1_CSV = os.path.join(RESULTS_DIR, "phase1_benchmarks.csv")
PHASE2_CSV = os.path.join(RESULTS_DIR, "phase2_json_reliability.csv")
PHASE3_CSV = os.path.join(RESULTS_DIR, "phase3_temperature_summary.csv")
PHASE4_CSV = os.path.join(RESULTS_DIR, "phase4_comparison_metrics.csv")

# Consistent color palette across all charts
COLORS = ["#4C72B0", "#DD8452", "#55A868", "#C44E52", "#8172B2"]
plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def _read_csv(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def _model_order(rows: list[dict]) -> list[str]:
    seen = []
    for r in rows:
        if r["model"] not in seen:
            seen.append(r["model"])
    return seen


def _grouped_mean(rows: list[dict], group_key: str, value_key: str) -> dict:
    """Mean of value_key, grouped by group_key, skipping missing/empty values."""
    sums, counts = {}, {}
    for r in rows:
        raw = r.get(value_key, "")
        if raw in ("", None, "None"):
            continue
        try:
            v = float(raw)
        except ValueError:
            continue
        g = r[group_key]
        sums[g] = sums.get(g, 0.0) + v
        counts[g] = counts.get(g, 0) + 1
    return {g: sums[g] / counts[g] for g in sums}


def chart_bar(data: dict, title: str, ylabel: str, filename: str, value_fmt: str = "{:.1f}"):
    """Generic single-series bar chart helper used by the simpler charts."""
    if not data:
        print(f"  Skipped '{filename}' -- no data available.")
        return None
    labels = list(data.keys())
    values = list(data.values())

    fig, ax = plt.subplots(figsize=(7, 4.5))
    bars = ax.bar(labels, values, color=COLORS[: len(labels)])
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, max(values) * 1.2 if values else 1)
    for bar, v in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(values) * 0.02,
                value_fmt.format(v), ha="center", fontsize=10)
    plt.xticks(rotation=15, ha="right")
    plt.tight_layout()
    out_path = os.path.join(CHARTS_DIR, filename)
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"  Saved {out_path}")
    return out_path


def chart_grouped_bar(rows: list[dict], category_key: str, group_key: str, value_key: str,
                       title: str, ylabel: str, filename: str):
    """Grouped bar chart: e.g. TPS per model, broken down by prompt category."""
    if not rows:
        print(f"  Skipped '{filename}' -- no data available.")
        return None

    models = _model_order(rows)
    categories = sorted({r[category_key] for r in rows})

    matrix = np.zeros((len(categories), len(models)))
    counts = np.zeros((len(categories), len(models)))
    for r in rows:
        raw = r.get(value_key, "")
        if raw in ("", None, "None"):
            continue
        try:
            v = float(raw)
        except ValueError:
            continue
        ci = categories.index(r[category_key])
        mi = models.index(r[group_key])
        matrix[ci, mi] += v
        counts[ci, mi] += 1
    with np.errstate(invalid="ignore", divide="ignore"):
        matrix = np.divide(matrix, counts, out=np.zeros_like(matrix), where=counts != 0)

    fig, ax = plt.subplots(figsize=(9, 5))
    x = np.arange(len(categories))
    width = 0.8 / len(models)
    for i, model in enumerate(models):
        ax.bar(x + i * width, matrix[:, i], width, label=model, color=COLORS[i % len(COLORS)])

    ax.set_xticks(x + width * (len(models) - 1) / 2)
    ax.set_xticklabels(categories, rotation=15, ha="right")
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.legend()
    plt.tight_layout()
    out_path = os.path.join(CHARTS_DIR, filename)
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"  Saved {out_path}")
    return out_path


def chart_temperature_consistency(rows: list[dict], filename: str = "temperature_consistency.png"):
    """Line chart: consistency_score vs temperature, one line per model."""
    if not rows:
        print(f"  Skipped '{filename}' -- no Phase 3 data available.")
        return None

    models = _model_order(rows)
    temps = sorted({float(r["temperature"]) for r in rows})

    fig, ax = plt.subplots(figsize=(7.5, 5))
    for i, model in enumerate(models):
        y = []
        for t in temps:
            vals = [float(r["consistency_score"]) for r in rows
                    if r["model"] == model and float(r["temperature"]) == t and r["consistency_score"]]
            y.append(sum(vals) / len(vals) if vals else None)
        ax.plot(temps, y, marker="o", label=model, color=COLORS[i % len(COLORS)], linewidth=2)

    ax.set_title("Output Consistency vs. Temperature", fontsize=13, fontweight="bold")
    ax.set_xlabel("Temperature")
    ax.set_ylabel("Consistency score (1.0 = identical outputs)")
    ax.set_ylim(0, 1.05)
    ax.legend()
    plt.tight_layout()
    out_path = os.path.join(CHARTS_DIR, filename)
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"  Saved {out_path}")
    return out_path


def chart_json_reliability(rows: list[dict], filename: str = "json_reliability.png"):
    """Stacked bar: first-attempt success vs retry-rescued vs hard failure, per model."""
    if not rows:
        print(f"  Skipped '{filename}' -- no Phase 2 data available.")
        return None

    models = _model_order(rows)
    first_try, retry_rescued, failed = [], [], []
    for model in models:
        model_rows = [r for r in rows if r["model"] == model]
        total = len(model_rows)
        ft = sum(1 for r in model_rows if r["success"] == "True" and r["attempts"] == "1")
        rr = sum(1 for r in model_rows if r["success"] == "True" and r["attempts"] != "1")
        fl = sum(1 for r in model_rows if r["success"] != "True")
        first_try.append(100 * ft / total)
        retry_rescued.append(100 * rr / total)
        failed.append(100 * fl / total)

    fig, ax = plt.subplots(figsize=(7.5, 5))
    x = np.arange(len(models))
    ax.bar(x, first_try, label="First-attempt success", color="#55A868")
    ax.bar(x, retry_rescued, bottom=first_try, label="Rescued by retry", color="#DD8452")
    bottom2 = [a + b for a, b in zip(first_try, retry_rescued)]
    ax.bar(x, failed, bottom=bottom2, label="Failed after retry", color="#C44E52")

    ax.set_xticks(x)
    ax.set_xticklabels(models, rotation=15, ha="right")
    ax.set_ylabel("% of structured-output trials")
    ax.set_title("JSON Output Reliability by Model", fontsize=13, fontweight="bold")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=3)
    plt.tight_layout()
    out_path = os.path.join(CHARTS_DIR, filename)
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"  Saved {out_path}")
    return out_path


def main():
    os.makedirs(CHARTS_DIR, exist_ok=True)
    generated = []

    print("Loading benchmark data...")
    phase1_rows = _read_csv(PHASE1_CSV)
    phase2_rows = _read_csv(PHASE2_CSV)
    phase3_rows = _read_csv(PHASE3_CSV)
    phase4_rows = _read_csv(PHASE4_CSV)

    print("\nGenerating Phase 1 charts (per-model performance)...")
    tps = _grouped_mean(phase1_rows, "model", "tokens_per_second")
    generated.append(chart_bar(tps, "Average Tokens Per Second by Model", "Tokens/sec", "phase1_tps.png"))

    latency = _grouped_mean(phase1_rows, "model", "total_seconds")
    generated.append(chart_bar(latency, "Average Total Latency by Model", "Seconds", "phase1_latency.png", "{:.2f}"))

    ram = _grouped_mean(phase1_rows, "model", "peak_ram_mb")
    generated.append(chart_bar(ram, "Peak RAM Usage by Model", "MB", "phase1_ram.png", "{:.0f}"))

    gpu_mem = _grouped_mean(phase1_rows, "model", "peak_gpu_mem_mb")
    if gpu_mem:
        generated.append(chart_bar(gpu_mem, "Peak GPU Memory Usage by Model", "MB", "phase1_gpu_mem.png", "{:.0f}"))

    ttft = _grouped_mean(phase1_rows, "model", "ttft_seconds")
    generated.append(chart_bar(ttft, "Average Time To First Token (TTFT) by Model", "Seconds", "phase1_ttft.png", "{:.3f}"))

    print("\nGenerating Phase 2 chart (JSON reliability)...")
    generated.append(chart_json_reliability(phase2_rows))

    print("\nGenerating Phase 3 chart (temperature consistency)...")
    generated.append(chart_temperature_consistency(phase3_rows))

    print("\nGenerating Phase 4 charts (comparison by category)...")
    generated.append(chart_grouped_bar(phase4_rows, "category", "model", "tokens_per_second",
                                        "TPS by Model and Prompt Category", "Tokens/sec", "phase4_tps_by_category.png"))
    generated.append(chart_grouped_bar(phase4_rows, "category", "model", "total_seconds",
                                        "Latency by Model and Prompt Category", "Seconds", "phase4_latency_by_category.png"))

    n_ok = len([g for g in generated if g])
    print(f"\nDone. {n_ok} charts saved to {CHARTS_DIR}")
    if n_ok == 0:
        print("\nNo charts were generated because no benchmark CSVs were found.")
        print("Run the benchmark scripts first:")
        print("  python -m benchmarks.run_benchmarks")
        print("  python -m benchmarks.json_reliability")
        print("  python -m benchmarks.temperature_experiments")
        print("  python -m benchmarks.model_comparison")


if __name__ == "__main__":
    main()
