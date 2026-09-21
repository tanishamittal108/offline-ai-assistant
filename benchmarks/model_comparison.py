from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from core.assistant import check_ollama_running, generate, generate_structured
from core.resource_monitor import ResourceMonitor
from core.schemas import TaskSummary, SentimentResult
from benchmarks.comparison_prompts import COMPARISON_PROMPTS

RESULTS_DIR = BASE_DIR / "results"
METRICS_CSV = RESULTS_DIR / "phase4_comparison_metrics.csv"
OUTPUTS_JSON = RESULTS_DIR / "phase4_comparison_outputs.json"
QUALITY_TEMPLATE_CSV = RESULTS_DIR / "phase4_quality_scoring_template.csv"

DEFAULT_MODELS = ["llama3", "phi3", "mistral"]


def _schema_for_json_prompt(prompt_entry: dict):
    task_text = prompt_entry.get("task", "").lower()
    return SentimentResult if "sentiment" in task_text else TaskSummary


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
            "model": model,
            "prompt_id": prompt_entry["id"],
            "category": prompt_entry["category"],
            "ttft_seconds": result.ttft_seconds if result else None,
            "total_seconds": result.total_seconds if result else None,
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
        },
        "output_text": text,
    }


def run_json_prompt(model: str, prompt_entry: dict, temperature: float = 0.0) -> dict:
    schema = _schema_for_json_prompt(prompt_entry)
    monitor = ResourceMonitor(interval=0.15)
    monitor.start()
    result = generate_structured(
        model=model,
        task_description=prompt_entry["task"],
        schema=schema,
        temperature=temperature,
        max_retries=1,
    )
    sample = monitor.stop()

    timing = result.timing
    return {
        "metrics": {
            "model": model,
            "prompt_id": prompt_entry["id"],
            "category": prompt_entry["category"],
            "ttft_seconds": timing.ttft_seconds if timing else None,
            "total_seconds": timing.total_seconds if timing else None,
            "tokens_per_second": timing.tokens_per_second if timing else None,
            "prompt_tokens": timing.prompt_tokens if timing else 0,
            "completion_tokens": timing.completion_tokens if timing else 0,
            "peak_ram_mb": sample.peak_ram_mb,
            "avg_cpu_percent": sample.avg_cpu_percent,
            "peak_gpu_mem_mb": sample.peak_gpu_mem_mb,
            "avg_gpu_util_percent": sample.avg_gpu_util_percent,
            "json_valid": result.success,
            "success": result.success,
            "error": result.error,
        },
        "output_text": result.raw_text,
    }


def main():
    parser = argparse.ArgumentParser(description="Multi-model benchmark across standard task suite")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    parser.add_argument("--temperature", type=float, default=0.7, help="Temperature for generative prompts")
    args = parser.parse_args()

    if not check_ollama_running():
        print("Error: Ollama service is not reachable at http://localhost:11434.")
        sys.exit(1)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    all_metrics = []
    all_outputs = {}
    quality_rows = []

    for model in args.models:
        all_outputs[model] = {}
        print(f"\nModel: {model} ({len(COMPARISON_PROMPTS)} prompts)\n" + "-" * 60)

        for i, prompt_entry in enumerate(COMPARISON_PROMPTS, 1):
            if prompt_entry["category"] == "json":
                outcome = run_json_prompt(model, prompt_entry)
            else:
                outcome = run_text_prompt(model, prompt_entry, args.temperature)

            all_metrics.append(outcome["metrics"])
            all_outputs[model][prompt_entry["id"]] = outcome["output_text"]

            m = outcome["metrics"]
            status = "OK" if m["success"] else f"FAIL: {m['error']}"
            ttft_str = f"{m['ttft_seconds']}s" if m["ttft_seconds"] else "n/a"
            print(f"  [{i:02d}/{len(COMPARISON_PROMPTS)}] {prompt_entry['id']} ({prompt_entry['category']}) -> TTFT: {ttft_str} | {status}")

            quality_rows.append({
                "model": model,
                "prompt_id": prompt_entry["id"],
                "category": prompt_entry["category"],
                "prompt_text": prompt_entry.get("prompt") or prompt_entry.get("task"),
                "output_text": outcome["output_text"][:500].replace("\n", " "),
                "quality_score_1_to_5": "",
            })

    if all_metrics:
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

        print(f"\nSaved benchmark metrics to {METRICS_CSV}")
        print(f"Saved generated raw outputs to {OUTPUTS_JSON}")
        print(f"Exported qualitative review sheet to {QUALITY_TEMPLATE_CSV}")


if __name__ == "__main__":
    main()