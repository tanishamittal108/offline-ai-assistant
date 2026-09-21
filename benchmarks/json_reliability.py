from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from core.assistant import check_ollama_running, generate_structured
from core.schemas import CodeReviewResult, SentimentResult, TaskSummary

RESULTS_DIR = BASE_DIR / "results"
OUTPUT_CSV = RESULTS_DIR / "phase2_json_reliability.csv"

DEFAULT_MODELS = ["llama3", "phi3", "mistral"]

TASKS = [
    {
        "id": "summary_ai_safety",
        "schema": TaskSummary,
        "schema_name": "TaskSummary",
        "task": "Summarize the following text and provide your confidence: "
                "'Reinforcement learning from human feedback (RLHF) aligns model outputs with human preferences.'",
    },
    {
        "id": "summary_distributed_systems",
        "schema": TaskSummary,
        "schema_name": "TaskSummary",
        "task": "Summarize the following and give a confidence score: "
                "'In distributed systems, the CAP theorem states that a system can provide at most two of three guarantees: Consistency, Availability, and Partition tolerance.'",
    },
    {
        "id": "sentiment_review_positive",
        "schema": SentimentResult,
        "schema_name": "SentimentResult",
        "task": "Analyze the sentiment of this product review: "
                "'This laptop exceeded my expectations -- fast, light, and the battery lasts all day.'",
    },
    {
        "id": "sentiment_review_negative",
        "schema": SentimentResult,
        "schema_name": "SentimentResult",
        "task": "Analyze the sentiment of this product review: "
                "'Terrible build quality, broke after two days, and customer support never responded.'",
    },
    {
        "id": "code_review_buggy",
        "schema": CodeReviewResult,
        "schema_name": "CodeReviewResult",
        "task": "Review this Python code for bugs: "
                "'def divide(a, b): return a / b' -- check for zero division handling.",
    },
]


def main():
    parser = argparse.ArgumentParser(description="Evaluate structured JSON adherence and recovery")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    parser.add_argument("--trials", type=int, default=3, help="Number of repetitions per task")
    parser.add_argument("--temperature", type=float, default=0.0, help="Sampling temperature")
    args = parser.parse_args()

    if not check_ollama_running():
        print("Error: Ollama service is not reachable at http://localhost:11434.")
        sys.exit(1)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    rows = []

    for model in args.models:
        print(f"\nModel: {model}\n" + "-" * 50)
        for task_entry in TASKS:
            first_attempt_successes = 0
            final_successes = 0
            retry_rescues = 0
            failures = 0

            for trial in range(args.trials):
                result = generate_structured(
                    model=model,
                    task_description=task_entry["task"],
                    schema=task_entry["schema"],
                    temperature=args.temperature,
                    max_retries=1,
                )

                if result.success and result.attempts == 1:
                    first_attempt_successes += 1
                    final_successes += 1
                elif result.success and result.attempts > 1:
                    retry_rescues += 1
                    final_successes += 1
                else:
                    failures += 1

                rows.append({
                    "model": model,
                    "task_id": task_entry["id"],
                    "schema": task_entry["schema_name"],
                    "trial": trial,
                    "success": result.success,
                    "attempts": result.attempts,
                    "error": result.error or "",
                })

            print(
                f"  [{task_entry['id']}] "
                f"first-try: {first_attempt_successes}/{args.trials} | "
                f"rescued: {retry_rescues}/{args.trials} | "
                f"final: {final_successes}/{args.trials} | "
                f"failed: {failures}/{args.trials}"
            )

    if rows:
        with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nSaved {len(rows)} trials to {OUTPUT_CSV}")


if __name__ == "__main__":
    main()