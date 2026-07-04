#!/usr/bin/env python3
"""
benchmarks/model_comparison.py
=================================
PHASE 4: Model Comparison Study

Runs the 40 standardized prompts (benchmarks/comparison_prompts.py) --
covering reasoning, coding, summarization, structured JSON generation,
and general knowledge -- against every model, and records:

    - TTFT, TPS, total latency (via core.assistant.generate)
    - Peak RAM / avg CPU / GPU mem+util (via core.resource_monitor)
    - JSON validity (for the "json" category, via generate_structured)
    - Raw output text, saved separately for manual quality scoring

IMPORTANT ON "Response Quality":
Response quality (coherence, correctness, helpfulness) is NOT something
that can be measured automatically without either (a) a human rater or
(b) a much larger "judge" LLM grading outputs, which this offline,
fully-local project intentionally avoids depending on. This script
exports a quality_scoring_template.csv with every (model, prompt, output)
triple and an empty `quality_score_1_to_5` column for you to fill in by
hand (or have a teammate / professor fill in) -- spending 20-30 minutes
scoring this is what turns this study into defensible data instead of
a guess, and is exactly the kind of rigor an interviewer will respect.

Writes:
    results/phase4_comparison_metrics.csv     (timing + resource + JSON validity)
    results/phase4_comparison_outputs.json    (full text outputs)
    results/phase4_quality_scoring_template.csv (for manual quality scoring)

Run:
    python -m benchmarks.model_comparison
    python -m benchmarks.model_comparison --models llama3.2:3b phi4-mini
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.assistant import check_ollama_running, generate, generate_structured
from core.resource_monitor import ResourceMonitor
from core.schemas import TaskSummary, SentimentResult
from benchmarks.comparison_prompts import COMPARISON_PROMPTS

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
METRICS_CSV = os.path.join(RESULTS_DIR, "phase4_comparison_metrics.csv")
OUTPUTS_JSON = os.path.join(RESULTS_DIR, "phase4_comparison_outputs.json")
QUALITY_TEMPLATE_CSV = os.path.join(RESULTS_DIR, "phase4_quality_scoring_template.csv")

DEFAULT_MODELS = ["llama3.2:3b", "phi4-mini", "mistral:7b"]

# JSON-category prompts are split between two schemas based on phrasing,
# mirroring how json_reliability.py selects schemas.
def _schema_for_json_prompt(prompt_entry: dict):
    return SentimentResult if "sentiment" in prompt_entry["task"].lower() else TaskSummary


def run_text_prompt(model: str, prompt_entry: dict, temperature: float = 0.7) -> dict:
    monitor = ResourceMonitor(interval=0.15)
    monitor.start()
    error = None
    try:
        result = generate(model=model, prompt=prompt_entry["prompt"], temperature=temperature)
        text = result.text
    except Exception as e:
        result = None
        text = ""
        error = str(e)
    sample = monitor.stop()

    return {
        "metrics": {
            "model": model, "prompt_id": prompt_entry["id"], "category": prompt_entry["category"],
            "ttft_seconds": result.ttft_seconds if result else None,
            "total_seconds": result.total_seconds if result else None,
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
        },
        "output_text": text,
    }


def run_json_prompt(model: str, prompt_entry: dict, temperature: float = 0.0) -> dict:
    schema = _schema_for_json_prompt(prompt_entry)
    monitor = ResourceMonitor(interval=0.15)
    monitor.start()
    result = generate_structured(
        model=model, task_description=prompt_entry["task"], schema=schema,
        temperature=temperature, max_retries=1,
    )
    sample = monitor.stop()

    timing = result.timing
    return {
        "metrics": {
            "model": model, "prompt_id": prompt_entry["id"], "category": prompt_entry["category"],
            "ttft_seconds": timing.ttft_seconds if timing else None,
            "total_seconds": timing.total_seconds if timing else None,
            "tokens_per_second": timing.tokens_per_second if timing else None,
            "prompt_tokens": timing.prompt_tokens if timing else 0,
            "completion_tokens": timing.completion_tokens if timing else 0,
            "peak_ram_mb": round(sample.peak_ram_mb, 1),
            "avg_cpu_percent": round(sample.avg_cpu_percent, 1),
            "peak_gpu_mem_mb": round(sample.peak_gpu_mem_mb, 1) if sample.peak_gpu_mem_mb else None,
            "avg_gpu_util_percent": round(sample.avg_gpu_util_percent, 1) if sample.avg_gpu_util_percent else None,
            "json_valid": result.success,
            "success": result.success,
            "error": result.error,
        },
        "output_text": result.raw_text,
    }


def main():
    parser = argparse.ArgumentParser(description="Phase 4: full model comparison study")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    parser.add_argument("--temperature", type=float, default=0.7,
                         help="Temperature for non-JSON prompts (JSON prompts always use 0.0)")
    args = parser.parse_args()

    if not check_ollama_running():
        print("ERROR: Ollama is not reachable at http://localhost:11434. Start it with: ollama serve")
        sys.exit(1)

    os.makedirs(RESULTS_DIR, exist_ok=True)

    all_metrics = []
    all_outputs = {}  # model -> prompt_id -> text
    quality_rows = []

    for model in args.models:
        all_outputs[model] = {}
        print(f"\n{'='*70}\nModel: {model}  ({len(COMPARISON_PROMPTS)} prompts)\n{'='*70}")

        for i, prompt_entry in enumerate(COMPARISON_PROMPTS, 1):
            if prompt_entry["category"] == "json":
                outcome = run_json_prompt(model, prompt_entry)
            else:
                outcome = run_text_prompt(model, prompt_entry, args.temperature)

            all_metrics.append(outcome["metrics"])
            all_outputs[model][prompt_entry["id"]] = outcome["output_text"]

            m = outcome["metrics"]
            status = "OK" if m["success"] else f"FAIL: {m['error']}"
            ttft_str = f"{m['ttft_seconds']:.2f}s" if m["ttft_seconds"] else "n/a"
            print(f"  [{i}/{len(COMPARISON_PROMPTS)}] {prompt_entry['id']} ({prompt_entry['category']}) "
                  f"-> TTFT={ttft_str} {status}")

            quality_rows.append({
                "model": model,
                "prompt_id": prompt_entry["id"],
                "category": prompt_entry["category"],
                "prompt_text": prompt_entry.get("prompt") or prompt_entry.get("task"),
                "output_text": outcome["output_text"][:500].replace("\n", " "),  # preview, truncated
                "quality_score_1_to_5": "",  # <-- fill in manually after review
            })

    with open(METRICS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_metrics[0].keys()))
        writer.writeheader()
        writer.writerows(all_metrics)

    with open(OUTPUTS_JSON, "w", encoding="utf-8") as f:
        json.dump(all_outputs, f, indent=2)

    with open(QUALITY_TEMPLATE_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(quality_rows[0].keys()))
        writer.writeheader()
        writer.writerows(quality_rows)

    print(f"\nWrote metrics to {METRICS_CSV}")
    print(f"Wrote full outputs to {OUTPUTS_JSON}")
    print(f"Wrote quality scoring template to {QUALITY_TEMPLATE_CSV}")
    print("\nNEXT STEP: open phase4_quality_scoring_template.csv and fill in quality_score_1_to_5")
    print("(1=unusable, 3=acceptable, 5=excellent) for each row, then re-run report generation.")


if __name__ == "__main__":
    main()
