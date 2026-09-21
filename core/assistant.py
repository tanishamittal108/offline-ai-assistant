from __future__ import annotations

import json
import time
import re
from dataclasses import dataclass, field
from typing import Generator, Optional, Type, TypeVar

import requests
from pydantic import BaseModel, ValidationError

OLLAMA_HOST = "http://localhost:11434"
DEFAULT_TIMEOUT = 120

T = TypeVar("T", bound=BaseModel)


@dataclass
class GenerationResult:
    text: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    ttft_seconds: Optional[float] = None
    total_seconds: float = 0.0
    tokens_per_second: Optional[float] = None
    raw_chunks: list = field(default_factory=list)


def _stream_ollama(
    model: str,
    prompt: str,
    temperature: float = 0.7,
    system: Optional[str] = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> Generator[dict, None, None]:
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
            if line:
                yield json.loads(line.decode("utf-8"))


def generate(
    model: str,
    prompt: str,
    temperature: float = 0.7,
    system: Optional[str] = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> GenerationResult:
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

    prompt_tokens = final_chunk.get("prompt_eval_count", 0)
    completion_tokens = final_chunk.get("eval_count", 0)
    eval_duration_ns = final_chunk.get("eval_duration", 0)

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
        ttft_seconds=round(ttft, 3) if ttft else None,
        total_seconds=round(total_seconds, 3),
        tokens_per_second=round(tps, 2) if tps else 0.0,
        raw_chunks=raw_chunks,
    )


class StructuredResult:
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
    text = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        return fence_match.group(1)

    brace_match = re.search(r"\{.*\}", text, re.DOTALL)
    if brace_match:
        return brace_match.group(0)

    return None


def _build_json_prompt(task_description: str, schema_json: dict) -> str:
    schema_str = json.dumps(schema_json, indent=2)
    return f"""You are a JSON-generating API. You must respond with ONLY a single valid JSON object and nothing else.

Task: {task_description}

Required JSON schema:
{schema_str}

Rules:
- Output ONLY the JSON object. No explanations, no markdown fences, no preamble.
- Every field in the schema is required.
- Strings must be valid JSON strings (properly escaped).
- Do not wrap the JSON in ```json``` code blocks.

JSON object:"""


def _build_corrective_prompt(
    task_description: str, schema_json: dict, bad_output: str, error_message: str
) -> str:
    schema_str = json.dumps(schema_json, indent=2)
    return f"""Your previous response was supposed to be a single valid JSON object matching this schema:
{schema_str}

Your previous response was:
{bad_output}

It failed validation with this error:
{error_message}

Task: {task_description}

Fix the JSON and respond with ONLY the corrected, valid JSON object without markdown fences or explanations."""


def generate_structured(
    model: str,
    task_description: str,
    schema: Type[T],
    temperature: float = 0.0,
    max_retries: int = 1,
    timeout: int = DEFAULT_TIMEOUT,
) -> StructuredResult:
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
            last_error = "No JSON object found in output."
        else:
            try:
                parsed = json.loads(json_block)
                validated = schema.model_validate(parsed)
                return StructuredResult(
                    success=True,
                    data=validated,
                    raw_text=result.text,
                    attempts=attempt,
                    timing=last_timing,
                )
            except json.JSONDecodeError as e:
                last_error = f"Malformed JSON: {e}"
            except ValidationError as e:
                last_error = f"Pydantic validation error: {e}"

        if attempt <= max_retries:
            prompt = _build_corrective_prompt(
                task_description, schema_json, last_raw_text, last_error
            )
        attempt += 1

    return StructuredResult(
        success=False,
        data=None,
        error=last_error,
        raw_text=last_raw_text,
        attempts=attempt - 1,
        timing=last_timing,
    )


def list_local_models() -> list[str]:
    resp = requests.get(f"{OLLAMA_HOST}/api/tags", timeout=10)
    resp.raise_for_status()
    return [m["name"] for m in resp.json().get("models", [])]


def check_ollama_running() -> bool:
    try:
        requests.get(f"{OLLAMA_HOST}/api/tags", timeout=3)
        return True
    except requests.exceptions.RequestException:
        return False