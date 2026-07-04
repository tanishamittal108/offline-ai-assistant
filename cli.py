#!/usr/bin/env python3
"""
cli.py
======
Command-line interface for the Offline Local AI Assistant.

This is a thin presentation layer over core/assistant.py -- it contains
no inference logic of its own, only argument parsing, printing, and
mode selection. That separation is intentional: the same logic backing
this CLI also backs api.py (FastAPI), so the two interfaces can never
silently diverge in behavior.

Usage examples:
    python cli.py chat --model llama3.2:3b --prompt "Explain recursion"
    python cli.py chat --model phi4-mini --prompt "Hi" --temperature 0.0
    python cli.py json --model mistral:7b --task "Summarize: AI ethics is..."
    python cli.py models
"""

from __future__ import annotations

import argparse
import sys
import time

from core.assistant import (
    check_ollama_running,
    generate,
    generate_structured,
    list_local_models,
)
from core.schemas import TaskSummary


def cmd_models(_args: argparse.Namespace) -> None:
    if not check_ollama_running():
        print("ERROR: Could not reach Ollama at http://localhost:11434.")
        print("Is the Ollama server running? Try: ollama serve")
        sys.exit(1)
    models = list_local_models()
    if not models:
        print("No models currently pulled. Try: ollama pull llama3.2:3b")
        return
    print("Locally available models:")
    for m in models:
        print(f"  - {m}")


def cmd_chat(args: argparse.Namespace) -> None:
    if not check_ollama_running():
        print("ERROR: Could not reach Ollama at http://localhost:11434.")
        print("Is the Ollama server running? Try: ollama serve")
        sys.exit(1)

    print(f"Model: {args.model}  |  Temperature: {args.temperature}")
    print("-" * 60)

    start = time.perf_counter()
    result = generate(model=args.model, prompt=args.prompt, temperature=args.temperature)
    elapsed = time.perf_counter() - start

    print(result.text)
    print("-" * 60)
    print(f"TTFT: {result.ttft_seconds:.3f}s" if result.ttft_seconds else "TTFT: n/a")
    print(f"Total latency: {elapsed:.3f}s")
    if result.tokens_per_second:
        print(f"Throughput: {result.tokens_per_second:.1f} tokens/sec")
    print(f"Tokens: {result.prompt_tokens} prompt / {result.completion_tokens} completion")


def cmd_json(args: argparse.Namespace) -> None:
    if not check_ollama_running():
        print("ERROR: Could not reach Ollama at http://localhost:11434.")
        print("Is the Ollama server running? Try: ollama serve")
        sys.exit(1)

    print(f"Model: {args.model}  |  Schema: TaskSummary  |  Temperature: {args.temperature}")
    print("-" * 60)

    result = generate_structured(
        model=args.model,
        task_description=args.task,
        schema=TaskSummary,
        temperature=args.temperature,
        max_retries=1,
    )

    if result.success:
        print("Validated JSON output:")
        print(result.data.model_dump_json(indent=2))
        print(f"\nSucceeded on attempt {result.attempts}.")
    else:
        print("FAILED to produce valid JSON after retries.")
        print(f"Last error: {result.error}")
        print(f"Raw model output:\n{result.raw_text}")
        sys.exit(2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Offline Local AI Assistant -- CLI interface (Ollama-backed, no internet required)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_models = sub.add_parser("models", help="List locally available Ollama models")
    p_models.set_defaults(func=cmd_models)

    p_chat = sub.add_parser("chat", help="Plain text generation")
    p_chat.add_argument("--model", required=True, help="e.g. llama3.2:3b, phi4-mini, mistral:7b")
    p_chat.add_argument("--prompt", required=True, help="The prompt to send")
    p_chat.add_argument("--temperature", type=float, default=0.7)
    p_chat.set_defaults(func=cmd_chat)

    p_json = sub.add_parser("json", help="Structured JSON generation (TaskSummary schema)")
    p_json.add_argument("--model", required=True)
    p_json.add_argument("--task", required=True, help="Natural-language description of the task")
    p_json.add_argument("--temperature", type=float, default=0.0)
    p_json.set_defaults(func=cmd_json)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
