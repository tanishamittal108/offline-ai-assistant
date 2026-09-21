from __future__ import annotations

import argparse
import csv
import difflib
import json
import statistics
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from core.assistant import check_ollama_running, generate

RESULTS_DIR = BASE_DIR / "results"
JSON_OUTPUT = RESULTS_DIR / "phase3_temperature_outputs.json"
CSV_OUTPUT = RESULTS_DIR / "phase3_temperature_summary.csv"

DEFAULT_MODELS = ["llama3", "phi3", "mistral"]
TEMPERATURES = [0.0, 0.5, 0.7]

PROMPTS = [
    {"id": "explain_recursion", "prompt": "Explain recursion in programming, with a simple example."},
    {"id": "summarize_ai_ethics", "prompt": "Summarize the key concerns in AI ethics in a short paragraph."},
    {"id": "binary_search", "prompt": "Write a Python function that performs binary search on a sorted list."},
]


def pairwise_similarity(texts: list[str]) -> float:
    if len(texts) < 2:
        return 1.0
    ratios = []
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            ratios.append(difflib.SequenceMatcher(None, texts[i], texts[j]).ratio())
    return round(statistics.mean(ratios), 4)


def length_variance(texts: list[str]) -> float:
    lengths = [len(t) for t in texts]
    if len(lengths) < 2:
        return 0.0
    return round(statistics.stdev(lengths), 1)


def main():
    parser = argparse.ArgumentParser(description="Evaluate output variance across sampling temperatures")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    parser.add_argument("--repeats", type=int, default=3, help="Repetitions per temperature setting")
    args = parser.parse_args()

    if not check_ollama_running():
        print("Error: Ollama service is not reachable at http://localhost:11434.")
        sys.exit(1)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    full_outputs = {}
    summary_rows = []

    for model in args.models:
        full_outputs[model] = {}
        print(f"\nModel: {model}\n" + "-" * 50)

        for prompt_entry in PROMPTS:
            full_outputs[model][prompt_entry["id"]] = {}

            for temp in TEMPERATURES:
                texts = []
                ttfts, latencies, tps_values = [], [], []

                print(f"  [{prompt_entry['id']}] temp={temp} ({args.repeats} runs)...", end=" ", flush=True)
                for _ in range(args.repeats):
                    result = generate(model=model, prompt=prompt_entry["prompt"], temperature=temp)
                    texts.append(result.text)
                    if result.ttft_seconds is not None:
                        ttfts.append(result.ttft_seconds)
                    latencies.append(result.total_seconds)
                    if result.tokens_per_second is not None:
                        tps_values.append(result.tokens_per_second)

                full_outputs[model][prompt_entry["id"]][str(temp)] = texts

                similarity = pairwise_similarity(texts)
                len_var = length_variance(texts)

                avg_latency = round(statistics.mean(latencies), 3) if latencies else 0.0
                summary_rows.append({
                    "model": model,
                    "prompt_id": prompt_entry["id"],
                    "temperature": temp,
                    "repeats": args.repeats,
                    "avg_ttft_seconds": round(statistics.mean(ttfts), 3) if ttfts else None,
                    "avg_latency_seconds": avg_latency,
                    "avg_tokens_per_second": round(statistics.mean(tps_values), 1) if tps_values else None,
                    "consistency_score": similarity,
                    "length_stdev_chars": len_var,
                })
                print(f"Consistency: {similarity} | Stdev: {len_var} | Latency: {avg_latency}s")

    if full_outputs:
        with open(JSON_OUTPUT, "w", encoding="utf-8") as f:
            json.dump(full_outputs, f, indent=2)

    if summary_rows:
        with open(CSV_OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
            writer.writeheader()
            writer.writerows(summary_rows)

        print(f"\nSaved generation logs to {JSON_OUTPUT}")
        print(f"Saved temperature metrics to {CSV_OUTPUT}")


if __name__ == "__main__":
    main()