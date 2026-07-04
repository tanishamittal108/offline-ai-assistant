#!/usr/bin/env python3
"""
benchmarks/run_benchmarks.py
==============================
PHASE 1: Performance Benchmarking

For each model in MODELS_TO_TEST, runs a fixed set of benchmark prompts
and measures real, on-device:
    - Time To First Token (TTFT)
    - Tokens Per Second (TPS)
    - Total Response Latency
    - Peak RAM Usage
    - Average CPU Usage
    - Peak GPU memory + average GPU utilization (NVIDIA only)

Writes one row per (model, prompt) to results/phase1_benchmarks.csv.
This CSV is the single source of truth that charts/generate_charts.py
and report/build_report.py both read from -- nothing downstream is
hardcoded.

Run:
    python -m benchmarks.run_benchmarks
    python -m benchmarks.run_benchmarks --models llama3.2:3b mistral:7b
    python -m benchmarks.run_benchmarks --runs 3   # average over N repeats per prompt
"""

from __future__ import annotations

import argparse
import csv
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.assistant import check_ollama_running, generate, list_local_models
from core.resource_monitor import ResourceMonitor

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
OUTPUT_CSV = os.path.join(RESULTS_DIR, "phase1_benchmarks.csv")

DEFAULT_MODELS = ["llama3.2:3b", "phi4-mini", "mistral:7b"]

# A small, fixed benchmark prompt set spanning different output lengths,
# since TTFT/TPS behave differently for short vs. long generations.
BENCHMARK_PROMPTS = [
    {"id": "short_factual", "category": "knowledge",
     "prompt": "What is the capital of France? Answer in one sentence."},
    {"id": "medium_explanation", "category": "reasoning",
     "prompt": "Explain how a binary search algorithm works, in 3-4 sentences."},
    {"id": "long_generation", "category": "reasoning",
     "prompt": "Write a detailed explanation of how neural networks learn through "
               "backpropagation, covering forward pass, loss calculation, and weight updates."},
    {"id": "code_generation", "category": "coding",
     "prompt": "Write a Python function that checks if a string is a palindrome."},
    {"id": "summarization", "category": "summarization",
     "prompt": "Summarize the following in 2 sentences: Artificial intelligence ethics "
               "concerns the moral implications of AI systems, including bias, privacy, "
               "accountability, transparency, and the societal impact of automation on "
               "employment and decision-making processes across industries."},
]


def run_single_benchmark(model: str, prompt_entry: dict, temperature: float = 0.7) -> dict:
    monitor = ResourceMonitor(interval=0.15)
    monitor.start()

    start = time.perf_counter()
    error = None
    try:
        result = generate(model=model, prompt=prompt_entry["prompt"], temperature=temperature)
    except Exception as e:
        result = None
        error = str(e)
    total_seconds = time.perf_counter() - start

    sample = monitor.stop()

    row = {
        "model": model,
        "prompt_id": prompt_entry["id"],
        "category": prompt_entry["category"],
        "temperature": temperature,
        "ttft_seconds": result.ttft_seconds if result else None,
        "total_seconds": total_seconds,
        "tokens_per_second": result.tokens_per_second if result else None,
        "prompt_tokens": result.prompt_tokens if result else 0,
        "completion_tokens": result.completion_tokens if result else 0,
        "peak_ram_mb": round(sample.peak_ram_mb, 1),
        "avg_cpu_percent": round(sample.avg_cpu_percent, 1),
        "peak_gpu_mem_mb": round(sample.peak_gpu_mem_mb, 1) if sample.peak_gpu_mem_mb else None,
        "avg_gpu_util_percent": round(sample.avg_gpu_util_percent, 1) if sample.avg_gpu_util_percent else None,
        "json_valid": None,
        "success": error is None,
        "error": error,
    }
    return row


def main():
    parser = argparse.ArgumentParser(description="Phase 1: per-model performance benchmarking")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS,
                         help="Ollama model tags to benchmark")
    parser.add_argument("--runs", type=int, default=1,
                         help="Repeats per prompt (averaged); use 3+ for publication-quality numbers")
    parser.add_argument("--temperature", type=float, default=0.7)
    args = parser.parse_args()

    if not check_ollama_running():
        print("ERROR: Ollama is not reachable at http://localhost:11434.")
        print("Start it with: ollama serve")
        sys.exit(1)

    local_models = set(list_local_models())
    missing = [m for m in args.models if m not in local_models and m.split(":")[0] not in {x.split(":")[0] for x in local_models}]
    if missing:
        print(f"WARNING: these models don't appear to be pulled locally: {missing}")
        print(f"Locally available: {sorted(local_models)}")
        print("Pull missing models with: ollama pull <model_name>")

    os.makedirs(RESULTS_DIR, exist_ok=True)
    all_rows = []

    for model in args.models:
        print(f"\n{'='*70}\nBenchmarking model: {model}\n{'='*70}")
        for prompt_entry in BENCHMARK_PROMPTS:
            run_results = []
            for run_idx in range(args.runs):
                print(f"  [{prompt_entry['id']}] run {run_idx+1}/{args.runs}...", end=" ", flush=True)
                row = run_single_benchmark(model, prompt_entry, args.temperature)
                run_results.append(row)
                if row["success"]:
                    print(f"TTFT={row['ttft_seconds']:.2f}s  TPS={row['tokens_per_second']:.1f}  "
                          f"latency={row['total_seconds']:.2f}s  RAM={row['peak_ram_mb']:.0f}MB")
                else:
                    print(f"FAILED: {row['error']}")

            # Average numeric fields across runs for this prompt
            successful = [r for r in run_results if r["success"]]
            if not successful:
                all_rows.append(run_results[0])
                continue

            averaged = dict(successful[0])
            for key in ["ttft_seconds", "total_seconds", "tokens_per_second",
                        "peak_ram_mb", "avg_cpu_percent", "peak_gpu_mem_mb", "avg_gpu_util_percent"]:
                values = [r[key] for r in successful if r[key] is not None]
                averaged[key] = round(statistics.mean(values), 3) if values else None
            averaged["prompt_tokens"] = successful[0]["prompt_tokens"]
            averaged["completion_tokens"] = successful[0]["completion_tokens"]
            all_rows.append(averaged)

    fieldnames = list(all_rows[0].keys()) if all_rows else []
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"\nWrote {len(all_rows)} benchmark rows to {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
