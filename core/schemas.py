from __future__ import annotations
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field, field_validator


class TaskSummary(BaseModel):
    task: str
    summary: str
    confidence: float = Field(..., ge=0.0, le=1.0)


class SentimentResult(BaseModel):
    text_excerpt: str
    sentiment: Literal["positive", "negative", "neutral"]
    confidence: float = Field(..., ge=0.0, le=1.0)

    @field_validator("sentiment", mode="before")
    @classmethod
    def clean_sentiment(cls, v: Any) -> str:
        if isinstance(v, str):
            return v.strip().lower()
        return v


class CodeReviewResult(BaseModel):
    has_bugs: bool
    issues_found: int = Field(default=0, ge=0)
    summary: str


class QueryRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    use_rag: bool = False
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = 512


class QueryResponse(BaseModel):
    answer: str
    sources: List[str] = []
    tokens_per_second: float = 0.0
    latency: float = 0.0
    resources: Dict[str, Any] = {}


class BenchmarkRecord(BaseModel):
    model: str
    prompt_id: str
    category: str
    temperature: float = 0.7
    ttft_seconds: Optional[float] = None
    total_seconds: float
    tokens_per_second: Optional[float] = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    peak_ram_mb: Optional[float] = None
    avg_cpu_percent: Optional[float] = None
    peak_gpu_mem_mb: Optional[float] = None
    avg_gpu_util_percent: Optional[float] = None
    json_valid: Optional[bool] = None
    success: bool = True
    error: Optional[str] = None