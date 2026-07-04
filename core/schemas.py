"""
core/schemas.py
================
Pydantic models shared across the project:

  - TaskSummary: the example structured-output schema from the project
    spec ({"task": str, "summary": str, "confidence": float}).
  - Additional example schemas to demonstrate the engine works beyond
    one toy case (useful to show breadth in interviews / demos).
  - BenchmarkRecord: the schema benchmark scripts write to disk, so
    every CSV/JSON result file has a consistent, typed shape that the
    chart generator and report generator can both rely on.
"""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class TaskSummary(BaseModel):
    """The exact schema requested in the project spec."""
    task: str = Field(..., description="Short name of the task being performed")
    summary: str = Field(..., description="A concise natural-language summary")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Model's self-reported confidence, 0-1")

    @field_validator("confidence")
    @classmethod
    def confidence_in_range(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError("confidence must be between 0.0 and 1.0")
        return v


class SentimentResult(BaseModel):
    """A second example schema, used in benchmarks/model_comparison.py
    to prove the JSON-reliability harness generalizes beyond one schema."""
    text_excerpt: str = Field(..., description="Short excerpt of the text being analyzed")
    sentiment: str = Field(..., description="One of: positive, negative, neutral")
    confidence: float = Field(..., ge=0.0, le=1.0)

    @field_validator("sentiment")
    @classmethod
    def sentiment_must_be_valid(cls, v: str) -> str:
        allowed = {"positive", "negative", "neutral"}
        if v.lower() not in allowed:
            raise ValueError(f"sentiment must be one of {allowed}, got '{v}'")
        return v.lower()


class CodeReviewResult(BaseModel):
    """A third example schema used for the coding-category prompts in
    the model comparison study."""
    has_bugs: bool
    issues_found: int = Field(..., ge=0)
    summary: str


class BenchmarkRecord(BaseModel):
    """
    One row of benchmark data. Every benchmark script in this project
    appends rows of this exact shape to its output CSV, so
    charts/generate_charts.py and report/build_report.py can consume
    any of them without per-script custom parsing.
    """
    model: str
    prompt_id: str
    category: str  # reasoning | coding | summarization | json | knowledge
    temperature: float
    ttft_seconds: Optional[float] = None
    total_seconds: float
    tokens_per_second: Optional[float] = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    peak_ram_mb: Optional[float] = None
    avg_cpu_percent: Optional[float] = None
    peak_gpu_mem_mb: Optional[float] = None
    avg_gpu_util_percent: Optional[float] = None
    json_valid: Optional[bool] = None  # only set for structured-output prompts
    success: bool = True
    error: Optional[str] = None
