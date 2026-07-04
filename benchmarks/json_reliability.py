#!/usr/bin/env python3
"""
benchmarks/json_reliability.py
=================================
PHASE 2: Structured Output & Reliability Testing

Runs a battery of structured-output tasks against each model using
core.assistant.generate_structured(), which:
    1. Builds a JSON-forcing prompt
    2. Parses + validates against a Pydantic schema
    3. Retries once with a corrective re-prompt on failure
    4. Fails gracefully (typed failure, not an exception) if still invalid

This script measures, per model:
    - First-attempt success rate (no retry needed)
    - Final success rate (after the one allowed retry)
    - How often the retry mechanism was needed and how often it helped
    - Failure categories (malformed JSON vs. schema validation failure)

Writes:
    results/phase2_json_reliability.csv

Run:
    python -m benchmarks.json_reliability
    python -m benchmarks.json_reliability --models llama3.2:3b --trials 10
"""

from __future__ import annotations

import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.assistant import check_ollama_running, generate_structured
from core.schemas import CodeReviewResult, SentimentResult, TaskSummary

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
OUTPUT_CSV = os.path.join(RESULTS_DIR, "phase2_json_reliability.csv")

DEFAULT_MODELS = ["llama3.2:3b", "phi4-mini", "mistral:7b"]

# Tasks spanning multiple schemas, so the reliability numbers reflect
# general structured-output ability, not memorization of one schema shape.
TASKS = [
    {"id": "summary_ai_safety", "schema": TaskSummary, "schema_name": "TaskSummary",
     "task": "Summarize the following text and provide your confidence: "
             "'Reinforcement learning from human feedback (RLHF) is a technique used to "
             "align language model outputs with human preferences by training a reward "
             "model on human-ranked outputs.'"},
    {"id": "summary_distributed_systems", "schema": TaskSummary, "schema_name": "TaskSummary",
     "task": "Summarize the following and give a confidence score: "
             "'In distributed systems, the CAP theorem states that a system can provide "
             "at most two of three guarantees: Consistency, Availability, and Partition tolerance.'"},
    {"id": "sentiment_review_positive", "schema": SentimentResult, "schema_name": "SentimentResult",
     "task": "Analyze the sentiment of this product review: "
             "'This laptop exceeded my expectations -- fast, light, and the battery lasts all day.'"},
    {"id": "sentiment_review_negative", "schema": SentimentResult, "schema_name": "SentimentResult",
     "task": "Analyze the sentiment of this product review: "
             "'Terrible build quality, broke after two days, and customer support never responded.'"},
    {"id": "code_review_buggy", "schema": CodeReviewResult, "schema_name": "CodeReviewResult",
     "task": "Review this Python code for bugs: "
             "'def divide(a, b): return a / b' -- note there is no zero-division check."},
]


def main():
    parser = argparse.ArgumentParser(description="Phase 2: JSON structured output reliability testing")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    parser.add_argument("--trials", type=int, default=5,
                         help="Repeats per (model, task) combination, for a meaningful success rate")
    parser.add_argument("--temperature", type=float, default=0.0,
                         help="Structured output defaults to temperature=0.0 for determinism")
    args = parser.parse_args()

    if not check_ollama_running():
        print("ERROR: Ollama is not reachable at http://localhost:11434. Start it with: ollama serve")
        sys.exit(1)

    os.makedirs(RESULTS_DIR, exist_ok=True)
    rows = []

    for model in args.models:
        print(f"\n{'='*70}\nModel: {model}\n{'='*70}")
        for task_entry in TASKS:
            first_attempt_successes = 0
            final_successes = 0
            retry_rescues = 0  # failed attempt 1, succeeded attempt 2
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

            print(f"  [{task_entry['id']}] first-try: {first_attempt_successes}/{args.trials}  "
                  f"retry-rescued: {retry_rescues}/{args.trials}  "
                  f"final success: {final_successes}/{args.trials}  "
                  f"hard failures: {failures}/{args.trials}")

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nWrote {len(rows)} trial rows to {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
