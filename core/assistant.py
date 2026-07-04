"""
core/assistant.py
==================
Shared inference engine for the Offline Local AI Assistant.

Both the CLI (cli.py) and the FastAPI service (api.py) import from this
module. Keeping the actual Ollama-calling logic in one place means the
two interfaces can never drift apart -- they are two thin wrappers
around the same engine.

Responsibilities of this module:
  1. Talk to a local Ollama server over HTTP (no cloud calls, ever).
  2. Provide plain text generation (`generate`) with streaming support
     so callers can measure Time-To-First-Token accurately.
  3. Provide structured JSON generation (`generate_structured`) that:
       - builds a prompt that forces JSON-only output
       - validates the result against a caller-supplied Pydantic model
       - retries once with a corrective re-prompt if validation fails
       - fails gracefully (returns a typed error result) if the retry
         also fails, instead of raising and crashing the caller
"""

from __future__ import annotations

import json
import time
import re
from dataclasses import dataclass, field
from typing import Any, Generator, Optional, Type, TypeVar

import requests
from pydantic import BaseModel, ValidationError

OLLAMA_HOST = "http://localhost:11434"
DEFAULT_TIMEOUT = 240  # seconds -- generous for CPU-bound/low-VRAM hardware, and for
                       # generate_structured(), which can run TWO full generations
                       # (original attempt + corrective retry) within one call

T = TypeVar("T", bound=BaseModel)


# ---------------------------------------------------------------------------
# Plain-text generation
# ---------------------------------------------------------------------------

@dataclass
class GenerationResult:
    """Everything a caller needs from a single generation call."""
    text: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    ttft_seconds: Optional[float] = None       # time to first streamed token
    total_seconds: float = 0.0                 # total wall-clock time
    tokens_per_second: Optional[float] = None  # completion_tokens / generation time
    raw_chunks: list = field(default_factory=list)  # for debugging / audits


def _stream_ollama(
    model: str,
    prompt: str,
    temperature: float = 0.7,
    system: Optional[str] = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> Generator[dict, None, None]:
    """
    Low-level generator that yields parsed JSON chunks from Ollama's
    streaming /api/generate endpoint. One chunk arrives per token (roughly).
    """
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": True,
        "options": {"temperature": temperature},
    }
    if system:
        payload["system"] = system

    with requests.post(
        f"{OLLAMA_HOST}/api/generate", json=payload, stream=True, timeout=timeout
    ) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if not line:
                continue
            yield json.loads(line.decode("utf-8"))


def generate(
    model: str,
    prompt: str,
    temperature: float = 0.7,
    system: Optional[str] = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> GenerationResult:
    """
    Run a plain text generation against a local Ollama model and capture
    timing metrics along the way (TTFT, total latency, TPS).

    This deliberately streams rather than using stream=False, because
    TTFT can only be measured by watching when the first token chunk
    arrives -- a non-streaming call only gives you total latency.
    """
    start = time.perf_counter()
    first_token_time: Optional[float] = None
    full_text_parts: list[str] = []
    raw_chunks: list = []
    final_chunk: dict = {}

    for chunk in _stream_ollama(model, prompt, temperature, system, timeout):
        if first_token_time is None and chunk.get("response"):
            first_token_time = time.perf_counter()
        if chunk.get("response"):
            full_text_parts.append(chunk["response"])
        raw_chunks.append(chunk)
        if chunk.get("done"):
            final_chunk = chunk

    end = time.perf_counter()
    total_seconds = end - start
    ttft = (first_token_time - start) if first_token_time else None

    # Ollama's final chunk includes useful native counters when done=True
    prompt_tokens = final_chunk.get("prompt_eval_count", 0)
    completion_tokens = final_chunk.get("eval_count", 0)
    eval_duration_ns = final_chunk.get("eval_duration", 0)  # generation-only time

    tps = None
    if completion_tokens and eval_duration_ns:
        tps = completion_tokens / (eval_duration_ns / 1e9)
    elif completion_tokens and ttft is not None and total_seconds > ttft:
        tps = completion_tokens / (total_seconds - ttft)

    return GenerationResult(
        text="".join(full_text_parts),
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        ttft_seconds=ttft,
        total_seconds=total_seconds,
        tokens_per_second=tps,
        raw_chunks=raw_chunks,
    )


# ---------------------------------------------------------------------------
# Structured JSON generation with validation + one corrective retry
# ---------------------------------------------------------------------------

class StructuredResult:
    """
    Typed result wrapper for generate_structured().

    success=True  -> `data` holds a validated instance of the requested model
    success=False -> `data` is None, `error` explains why, `raw_text` holds
                      whatever the model actually produced (for debugging)
    """

    def __init__(
        self,
        success: bool,
        data: Optional[BaseModel] = None,
        error: Optional[str] = None,
        raw_text: str = "",
        attempts: int = 1,
        timing: Optional[GenerationResult] = None,
    ):
        self.success = success
        self.data = data
        self.error = error
        self.raw_text = raw_text
        self.attempts = attempts
        self.timing = timing

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "data": self.data.model_dump() if self.data else None,
            "error": self.error,
            "raw_text": self.raw_text,
            "attempts": self.attempts,
        }


def _extract_json_block(text: str) -> Optional[str]:
    """
    Models often wrap JSON in markdown fences or add a sentence before/after
    it despite instructions not to. This pulls out the most plausible JSON
    object from the raw text rather than assuming the whole string is JSON.
    """
    text = text.strip()

    # Strip markdown code fences if present
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        return fence_match.group(1)

    # Fall back to the first {...} block (greedy across the whole string,
    # which works for single, non-nested-at-top-level JSON objects)
    brace_match = re.search(r"\{.*\}", text, re.DOTALL)
    if brace_match:
        return brace_match.group(0)

    return None


def _build_json_prompt(task_description: str, schema_json: dict) -> str:
    """
    Builds a prompt that pressures the model toward emitting ONLY a JSON
    object matching the schema. Small models are unreliable at following
    'soft' instructions, so this is intentionally repetitive and blunt --
    repetition of the constraint measurably reduces malformed output in
    practice with 3B-7B models.
    """
    schema_str = json.dumps(schema_json, indent=2)
    return f"""You are a JSON-generating API. You must respond with ONLY a single valid JSON object and nothing else.

Task: {task_description}

Required JSON schema:
{schema_str}

Rules:
- Output ONLY the JSON object. No explanations, no markdown fences, no preamble, no trailing commentary.
- Every field in the schema is required.
- Strings must be valid JSON strings (properly escaped).
- Do not wrap the JSON in ```json``` code blocks.
- Your entire response must be parseable by a strict JSON parser.

JSON object:"""


def _build_corrective_prompt(
    task_description: str, schema_json: dict, bad_output: str, error_message: str
) -> str:
    """
    The corrective re-prompt used on retry. It shows the model exactly
    what it produced and exactly why it failed, which is far more
    effective at fixing small-model JSON errors than just repeating the
    original prompt verbatim.
    """
    schema_str = json.dumps(schema_json, indent=2)
    return f"""Your previous response was supposed to be a single valid JSON object matching this schema:
{schema_str}

Your previous response was:
{bad_output}

That response FAILED validation with this error:
{error_message}

Task (repeated): {task_description}

Fix the JSON and respond with ONLY the corrected, valid JSON object. No explanations, no markdown fences, no commentary -- just the corrected JSON object."""


def generate_structured(
    model: str,
    task_description: str,
    schema: Type[T],
    temperature: float = 0.0,
    max_retries: int = 1,
    timeout: int = DEFAULT_TIMEOUT,
) -> StructuredResult:
    """
    Generate JSON output validated against `schema` (a Pydantic BaseModel
    subclass). Retries once with a corrective prompt if the first attempt
    is malformed or fails schema validation, then fails gracefully.

    temperature defaults to 0.0 here (not 0.7) because structured output
    tasks benefit from determinism -- see PHASE 3 / temperature analysis
    in the report for the empirical justification.
    """
    schema_json = schema.model_json_schema()
    prompt = _build_json_prompt(task_description, schema_json)

    attempt = 1
    last_raw_text = ""
    last_error = ""
    last_timing: Optional[GenerationResult] = None

    while attempt <= max_retries + 1:
        result = generate(model=model, prompt=prompt, temperature=temperature, timeout=timeout)
        last_timing = result
        last_raw_text = result.text

        json_block = _extract_json_block(result.text)
        if json_block is None:
            last_error = "No JSON object could be located in the model output."
        else:
            try:
                parsed = json.loads(json_block)
            except json.JSONDecodeError as e:
                last_error = f"Malformed JSON (json.JSONDecodeError): {e}"
            else:
                try:
                    validated = schema.model_validate(parsed)
                    return StructuredResult(
                        success=True,
                        data=validated,
                        raw_text=result.text,
                        attempts=attempt,
                        timing=last_timing,
                    )
                except ValidationError as e:
                    last_error = f"Pydantic validation failed: {e}"

        # Prepare a corrective retry
        if attempt <= max_retries:
            prompt = _build_corrective_prompt(
                task_description, schema_json, last_raw_text, last_error
            )
        attempt += 1

    # All attempts exhausted -- graceful failure, not an exception
    return StructuredResult(
        success=False,
        data=None,
        error=last_error,
        raw_text=last_raw_text,
        attempts=attempt - 1,
        timing=last_timing,
    )


# ---------------------------------------------------------------------------
# Convenience: list locally available models
# ---------------------------------------------------------------------------

def list_local_models() -> list[str]:
    """Returns the tags of models currently pulled into the local Ollama instance."""
    resp = requests.get(f"{OLLAMA_HOST}/api/tags", timeout=10)
    resp.raise_for_status()
    return [m["name"] for m in resp.json().get("models", [])]


def check_ollama_running() -> bool:
    """Quick health check used by CLI/API startup to fail fast with a clear message."""
    try:
        requests.get(f"{OLLAMA_HOST}/api/tags", timeout=3)
        return True
    except requests.exceptions.ConnectionError:
        return False
