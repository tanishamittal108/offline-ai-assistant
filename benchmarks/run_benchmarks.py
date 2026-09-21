from __future__ import annotations

import argparse
import csv
import statistics
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from core.assistant import check_ollama_running, generate, list_local_models
from core.resource_monitor import ResourceMonitor

RESULTS_DIR = BASE_DIR / "results"
OUTPUT_CSV = RESULTS_DIR / "phase1_benchmarks.csv"

DEFAULT_MODELS = ["llama3", "phi3", "mistral"]

BENCHMARK_PROMPTS = [
    {
        "id": "short_factual",
        "category": "knowledge",
        "prompt": "What is the capital of France? Answer in one sentence.",
    },
    {
        "id": "medium_explanation",
        "category": "reasoning",
        "prompt": "Explain how a binary search algorithm works, in 3-4 sentences.",
    },
    {
        "id": "long_generation",
        "category": "reasoning",
        "prompt": "Write a detailed explanation of how neural networks learn through backpropagation, covering forward pass, loss calculation, and weight updates.",
    },
    {
        "id": "code_generation",
        "category": "coding",
        "prompt": "Write a Python function that checks if a string is a palindrome.",
    },
    {
        "id": "summarization",
        "category": "summarization",
        "prompt": "Summarize the following in 2 sentences: Artificial intelligence ethics concerns the moral implications of AI systems, including bias, privacy, accountability, transparency, and the societal impact of automation.",
    },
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

    return {
        "model": model,
        "prompt_id": prompt_entry["id"],
        "category": prompt_entry["category"],
        "temperature": temperature,
        "ttft_seconds": result.ttft_seconds if result else None,
        "total_seconds": round(total_seconds, 3),
        "tokens_per_second": result.tokens_per_second if result else None,
        "prompt_tokens": result.prompt_tokens if result else 0,
        "completion_tokens": result.completion_tokens if result else 0,
        "peak_ram_mb": sample.peak_ram_mb,
        "avg_cpu_percent": sample.avg_cpu_percent,
        "peak_gpu_mem_mb": sample.peak_gpu_mem_mb,
        "avg_gpu_util_percent": sample.avg_gpu_util_percent,
        "json_valid": None,
        "success": error is None,
        "error": error,
    }


def main():
    parser = argparse.ArgumentParser(description="Performance benchmarking across models")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS, help="Ollama models to benchmark")
    parser.add_argument("--runs", type=int, default=1, help="Number of repetitions per prompt")
    parser.add_argument("--temperature", type=float, default=0.7)
    args = parser.parse_args()

    if not check_ollama_running():
        print("Error: Ollama service is not reachable at http://localhost:11434.")
        sys.exit(1)

    local_models = set(list_local_models())
    missing = [m for m in args.models if m not in local_models and m.split(":")[0] not in {x.split(":")[0] for x in local_models}]
    if missing:
        print(f"Warning: Models not found locally: {missing}")
        print(f"Available locally: {sorted(local_models)}")
        print("Pull missing models via: ollama run <model_name>")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    all_rows = []

    for model in args.models:
        print(f"\nModel: {model}\n" + "-" * 50)
        for prompt_entry in BENCHMARK_PROMPTS:
            run_results = []
            for run_idx in range(args.runs):
                print(f"  [{prompt_entry['id']}] run {run_idx + 1}/{args.runs}...", end=" ", flush=True)
                row = run_single_benchmark(model, prompt_entry, args.temperature)
                run_results.append(row)

                if row["success"]:
                    ttft = f"{row['ttft_seconds']}s" if row["ttft_seconds"] is not None else "n/a"
                    tps = f"{row['tokens_per_second']}" if row["tokens_per_second"] is not None else "0.0"
                    print(f"TTFT: {ttft} | TPS: {tps} | Latency: {row['total_seconds']}s | RAM: {row['peak_ram_mb']}MB")
                else:
                    print(f"FAILED: {row['error']}")

            successful = [r for r in run_results if r["success"]]
            if not successful:
                all_rows.append(run_results[0])
                continue

            averaged = dict(successful[0])
            for key in ["ttft_seconds", "total_seconds", "tokens_per_second",
                        "peak_ram_mb", "avg_cpu_percent", "peak_gpu_mem_mb", "avg_gpu_util_percent"]:
                values = [r[key] for r in successful if r[key] is not None]
                averaged[key] = round(statistics.mean(values), 3) if values else None

            all_rows.append(averaged)

    if all_rows:
        fieldnames = list(all_rows[0].keys())
        with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(all_rows)
        print(f"\nSaved {len(all_rows)} benchmark rows to {OUTPUT_CSV}")


if __name__ == "__main__":
    main()