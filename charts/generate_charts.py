from __future__ import annotations

import csv
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE_DIR = Path(__file__).parent.parent
RESULTS_DIR = BASE_DIR / "results"
CHARTS_DIR = RESULTS_DIR / "charts"

BENCHMARK_CSV = RESULTS_DIR / "phase1_benchmarks.csv"
JSON_RELIABILITY_CSV = RESULTS_DIR / "phase2_json_reliability.csv"
TEMPERATURE_CSV = RESULTS_DIR / "phase3_temperature_summary.csv"
COMPARISON_CSV = RESULTS_DIR / "phase4_comparison_metrics.csv"

COLORS = ["#4C72B0", "#DD8452", "#55A868", "#C44E52", "#8172B2"]

plt.rcParams.update({
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.2,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def _read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _model_order(rows: list[dict]) -> list[str]:
    seen = []
    for r in rows:
        m = r.get("model")
        if m and m not in seen:
            seen.append(m)
    return seen


def _grouped_mean(rows: list[dict], group_key: str, value_key: str) -> dict[str, float]:
    sums, counts = {}, {}
    for r in rows:
        raw = r.get(value_key)
        if raw in ("", None, "None"):
            continue
        try:
            val = float(raw)
        except ValueError:
            continue
        group = r.get(group_key)
        if group:
            sums[group] = sums.get(group, 0.0) + val
            counts[group] = counts.get(group, 0) + 1

    return {g: round(sums[g] / counts[g], 2) for g in sums if counts[g] > 0}


def chart_bar(data: dict, title: str, ylabel: str, filename: str, value_fmt: str = "{:.1f}"):
    if not data:
        return None

    labels = list(data.keys())
    values = list(data.values())

    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.bar(labels, values, color=COLORS[: len(labels)])
    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, max(values) * 1.2 if values else 1)

    for bar, v in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + (max(values) * 0.02 if values else 0.01),
            value_fmt.format(v),
            ha="center",
            fontsize=9,
        )

    plt.xticks(rotation=15, ha="right")
    plt.tight_layout()
    out_path = CHARTS_DIR / filename
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {out_path.name}")
    return str(out_path)


def chart_grouped_bar(
    rows: list[dict], category_key: str, group_key: str, value_key: str, title: str, ylabel: str, filename: str
):
    if not rows:
        return None

    models = _model_order(rows)
    categories = sorted({r[category_key] for r in rows if r.get(category_key)})
    if not models or not categories:
        return None

    matrix = np.zeros((len(categories), len(models)))
    counts = np.zeros((len(categories), len(models)))

    for r in rows:
        raw = r.get(value_key)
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

    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    x = np.arange(len(categories))
    width = 0.8 / len(models)

    for i, model in enumerate(models):
        ax.bar(x + i * width, matrix[:, i], width, label=model, color=COLORS[i % len(COLORS)])

    ax.set_xticks(x + width * (len(models) - 1) / 2)
    ax.set_xticklabels(categories, rotation=15, ha="right")
    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.legend()
    plt.tight_layout()

    out_path = CHARTS_DIR / filename
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {out_path.name}")
    return str(out_path)


def chart_temperature_consistency(rows: list[dict], filename: str = "temperature_consistency.png"):
    if not rows:
        return None

    models = _model_order(rows)
    temps = sorted({float(r["temperature"]) for r in rows if r.get("temperature")})

    fig, ax = plt.subplots(figsize=(7, 4))
    for i, model in enumerate(models):
        y = []
        for t in temps:
            vals = []
            for r in rows:
                if r.get("model") == model and float(r.get("temperature", -1)) == t:
                    try:
                        vals.append(float(r["consistency_score"]))
                    except (ValueError, KeyError):
                        pass
            y.append(round(sum(vals) / len(vals), 3) if vals else None)
        ax.plot(temps, y, marker="o", label=model, color=COLORS[i % len(COLORS)], linewidth=2)

    ax.set_title("Output Consistency vs Temperature", fontsize=12, fontweight="bold")
    ax.set_xlabel("Temperature")
    ax.set_ylabel("Consistency Score (1.0 = identical)")
    ax.set_ylim(0, 1.05)
    ax.legend()
    plt.tight_layout()

    out_path = CHARTS_DIR / filename
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {out_path.name}")
    return str(out_path)


def chart_json_reliability(rows: list[dict], filename: str = "json_reliability.png"):
    if not rows:
        return None

    models = _model_order(rows)
    first_try, retry_rescued, failed = [], [], []

    for model in models:
        model_rows = [r for r in rows if r.get("model") == model]
        total = len(model_rows)
        if total == 0:
            continue
        ft = sum(1 for r in model_rows if r.get("success") == "True" and str(r.get("attempts")) == "1")
        rr = sum(1 for r in model_rows if r.get("success") == "True" and str(r.get("attempts")) != "1")
        fl = sum(1 for r in model_rows if r.get("success") != "True")

        first_try.append(round(100 * ft / total, 1))
        retry_rescued.append(round(100 * rr / total, 1))
        failed.append(round(100 * fl / total, 1))

    fig, ax = plt.subplots(figsize=(7, 4))
    x = np.arange(len(models))
    ax.bar(x, first_try, label="First-attempt success", color="#55A868")
    ax.bar(x, retry_rescued, bottom=first_try, label="Rescued by retry", color="#DD8452")
    bottom2 = [a + b for a, b in zip(first_try, retry_rescued)]
    ax.bar(x, failed, bottom=bottom2, label="Failed", color="#C44E52")

    ax.set_xticks(x)
    ax.set_xticklabels(models, rotation=15, ha="right")
    ax.set_ylabel("% of Trials")
    ax.set_title("JSON Output Reliability by Model", fontsize=12, fontweight="bold")
    ax.legend(loc="lower right")
    plt.tight_layout()

    out_path = CHARTS_DIR / filename
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {out_path.name}")
    return str(out_path)


def main():
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    benchmark_rows = _read_csv(BENCHMARK_CSV)
    json_rows = _read_csv(JSON_RELIABILITY_CSV)
    temp_rows = _read_csv(TEMPERATURE_CSV)
    comparison_rows = _read_csv(COMPARISON_CSV)

    chart_bar(_grouped_mean(benchmark_rows, "model", "tokens_per_second"), "Average Throughput (TPS)", "Tokens/sec", "throughput_by_model.png")
    chart_bar(_grouped_mean(benchmark_rows, "model", "total_seconds"), "Average Total Latency", "Seconds", "latency_by_model.png", "{:.2f}")
    chart_bar(_grouped_mean(benchmark_rows, "model", "peak_ram_mb"), "Peak RAM Usage", "MB", "ram_usage_by_model.png", "{:.0f}")

    gpu_mem = _grouped_mean(benchmark_rows, "model", "peak_gpu_mem_mb")
    if gpu_mem:
        chart_bar(gpu_mem, "Peak GPU Memory Usage", "MB", "gpu_usage_by_model.png", "{:.0f}")

    chart_bar(_grouped_mean(benchmark_rows, "model", "ttft_seconds"), "Time to First Token (TTFT)", "Seconds", "ttft_by_model.png", "{:.3f}")
    chart_json_reliability(json_rows)
    chart_temperature_consistency(temp_rows)

    chart_grouped_bar(comparison_rows, "category", "model", "tokens_per_second", "Throughput by Task Category", "Tokens/sec", "category_throughput.png")
    chart_grouped_bar(comparison_rows, "category", "model", "total_seconds", "Latency by Task Category", "Seconds", "category_latency.png")


if __name__ == "__main__":
    main()