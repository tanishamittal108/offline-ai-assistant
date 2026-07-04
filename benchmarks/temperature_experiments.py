#!/usr/bin/env python3
"""
benchmarks/temperature_experiments.py
========================================
PHASE 3: Temperature Experiments

Runs the three fixed prompts specified in the project spec:
    1. Explain recursion.
    2. Summarize AI ethics.
    3. Write a Python function for binary search.

...at temperature = 0.0, 0.5, and 0.7, for each model. Captures:
    - Full text output (for qualitative comparison)
    - Latency / TPS (temperature can affect generation speed slightly
      due to sampling overhead, though the effect is usually small)
    - A simple, repeatable consistency metric: run each (model, prompt,
      temperature) combination N times and measure output variance via
      a normalized edit-distance / length-delta heuristic, since at
      temperature=0 outputs should be near-identical across repeats
      and at temperature=0.7 they should diverge measurably.

Writes:
    results/phase3_temperature_outputs.json   (full text, all runs)
    results/phase3_temperature_summary.csv    (variance + timing summary)

Run:
    python -m benchmarks.temperature_experiments
    python -m benchmarks.temperature_experiments --models llama3.2:3b --repeats 3
"""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.assistant import check_ollama_running, generate

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
JSON_OUTPUT = os.path.join(RESULTS_DIR, "phase3_temperature_outputs.json")
CSV_OUTPUT = os.path.join(RESULTS_DIR, "phase3_temperature_summary.csv")

DEFAULT_MODELS = ["llama3.2:3b", "phi4-mini", "mistral:7b"]
TEMPERATURES = [0.0, 0.5, 0.7]

PROMPTS = [
    {"id": "explain_recursion", "prompt": "Explain recursion in programming, with a simple example."},
    {"id": "summarize_ai_ethics", "prompt": "Summarize the key concerns in AI ethics in a short paragraph."},
    {"id": "binary_search", "prompt": "Write a Python function that performs binary search on a sorted list."},
]


def pairwise_similarity(texts: list[str]) -> float:
    """
    Returns the average pairwise similarity ratio (0-1) across all repeats
    of the same (model, prompt, temperature) combination, using
    difflib.SequenceMatcher. This is a standard, dependency-free way to
    quantify how much outputs vary run-to-run -- 1.0 means identical
    outputs every time (expected at temperature=0.0 for greedy decoding),
    lower values mean more variation (expected at higher temperatures).

    This is NOT a quality metric -- it measures consistency/determinism,
    which is a distinct axis from how good the output is.
    """
    if len(texts) < 2:
        return 1.0
    ratios = []
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            ratios.append(difflib.SequenceMatcher(None, texts[i], texts[j]).ratio())
    return round(statistics.mean(ratios), 4)


def length_variance(texts: list[str]) -> float:
    """Standard deviation of output length (chars) across repeats -- a
    second, complementary signal alongside textual similarity."""
    lengths = [len(t) for t in texts]
    if len(lengths) < 2:
        return 0.0
    return round(statistics.stdev(lengths), 1)


def main():
    parser = argparse.ArgumentParser(description="Phase 3: temperature experiments")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    parser.add_argument("--repeats", type=int, default=3,
                         help="How many times to repeat each (model, prompt, temp) combo "
                              "to measure consistency. 3 is a reasonable default; more is better but slower.")
    args = parser.parse_args()

    if not check_ollama_running():
        print("ERROR: Ollama is not reachable at http://localhost:11434. Start it with: ollama serve")
        sys.exit(1)

    os.makedirs(RESULTS_DIR, exist_ok=True)

    full_outputs = {}   # model -> prompt_id -> temperature -> [texts...]
    summary_rows = []

    for model in args.models:
        full_outputs[model] = {}
        print(f"\n{'='*70}\nModel: {model}\n{'='*70}")

        for prompt_entry in PROMPTS:
            full_outputs[model][prompt_entry["id"]] = {}

            for temp in TEMPERATURES:
                texts = []
                ttfts, latencies, tps_values = [], [], []

                print(f"  [{prompt_entry['id']}] temp={temp} -> {args.repeats} repeats...")
                for rep in range(args.repeats):
                    result = generate(model=model, prompt=prompt_entry["prompt"], temperature=temp)
                    texts.append(result.text)
                    if result.ttft_seconds:
                        ttfts.append(result.ttft_seconds)
                    latencies.append(result.total_seconds)
                    if result.tokens_per_second:
                        tps_values.append(result.tokens_per_second)

                full_outputs[model][prompt_entry["id"]][str(temp)] = texts

                similarity = pairwise_similarity(texts)
                len_var = length_variance(texts)

                summary_rows.append({
                    "model": model,
                    "prompt_id": prompt_entry["id"],
                    "temperature": temp,
                    "repeats": args.repeats,
                    "avg_ttft_seconds": round(statistics.mean(ttfts), 3) if ttfts else None,
                    "avg_latency_seconds": round(statistics.mean(latencies), 3),
                    "avg_tokens_per_second": round(statistics.mean(tps_values), 1) if tps_values else None,
                    "consistency_score": similarity,   # 1.0 = identical every run, lower = more variation
                    "length_stdev_chars": len_var,
                })
                print(f"    consistency={similarity}  length_stdev={len_var}  "
                      f"avg_latency={summary_rows[-1]['avg_latency_seconds']}s")

    with open(JSON_OUTPUT, "w", encoding="utf-8") as f:
        json.dump(full_outputs, f, indent=2)

    with open(CSV_OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)

    print(f"\nWrote full outputs to {JSON_OUTPUT}")
    print(f"Wrote summary table to {CSV_OUTPUT}")


if __name__ == "__main__":
    main()
