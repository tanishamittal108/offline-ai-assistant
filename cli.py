from __future__ import annotations

import argparse
import sys

from core.assistant import (
    check_ollama_running,
    generate,
    generate_structured,
    list_local_models,
)
from core.schemas import TaskSummary


def _ensure_ollama():
    if not check_ollama_running():
        print("Error: Could not reach Ollama at http://localhost:11434.")
        print("Please verify the Ollama service is running.")
        sys.exit(1)


def cmd_models(_args: argparse.Namespace) -> None:
    _ensure_ollama()
    models = list_local_models()
    if not models:
        print("No local models found. Pull one using: ollama run llama3")
        return
    print("Available Local Models:")
    for m in models:
        print(f"  - {m}")


def cmd_chat(args: argparse.Namespace) -> None:
    _ensure_ollama()

    # Interactive REPL mode if no prompt flag is passed
    if not args.prompt:
        print(f"Interactive Chat Session [{args.model}] | Temp: {args.temperature}")
        print("Type 'exit' or 'quit' to end the session.\n" + "-" * 50)
        while True:
            try:
                user_input = input("\nYou: ").strip()
                if not user_input:
                    continue
                if user_input.lower() in {"exit", "quit"}:
                    print("Exiting chat.")
                    break

                result = generate(model=args.model, prompt=user_input, temperature=args.temperature)
                print(f"\nAssistant: {result.text}")
                print(f"[{result.total_seconds}s | {result.tokens_per_second} tokens/sec]")
            except KeyboardInterrupt:
                print("\nSession aborted.")
                break
        return

    # Single-shot execution mode
    result = generate(model=args.model, prompt=args.prompt, temperature=args.temperature)
    print("-" * 50)
    print(result.text)
    print("-" * 50)
    print(f"Latency: {result.total_seconds}s | Speed: {result.tokens_per_second} tokens/sec")
    if result.ttft_seconds:
        print(f"TTFT: {result.ttft_seconds}s")
    print(f"Tokens: {result.prompt_tokens} prompt / {result.completion_tokens} completion")


def cmd_json(args: argparse.Namespace) -> None:
    _ensure_ollama()

    result = generate_structured(
        model=args.model,
        task_description=args.task,
        schema=TaskSummary,
        temperature=args.temperature,
        max_retries=1,
    )

    if result.success and result.data:
        print("Validated JSON Output:")
        print(result.data.model_dump_json(indent=2))
        print(f"\nCompleted in attempt {result.attempts}.")
    else:
        print("Failed to produce valid schema output.")
        print(f"Error: {result.error}")
        print(f"Raw Output:\n{result.raw_text}")
        sys.exit(2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cli.py", description="Offline Local AI Assistant CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_models = sub.add_parser("models", help="List pulled local models")
    p_models.set_defaults(func=cmd_models)

    p_chat = sub.add_parser("chat", help="Chat with a local model")
    p_chat.add_argument("--model", default="llama3", help="Model name (e.g. llama3, mistral)")
    p_chat.add_argument("--prompt", required=False, help="Single prompt string (optional)")
    p_chat.add_argument("--temperature", type=float, default=0.7)
    p_chat.set_defaults(func=cmd_chat)

    p_json = sub.add_parser("json", help="Structured JSON extraction task")
    p_json.add_argument("--model", default="llama3", help="Model name")
    p_json.add_argument("--task", required=True, help="Task description for JSON extraction")
    p_json.add_argument("--temperature", type=float, default=0.0)
    p_json.set_defaults(func=cmd_json)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()