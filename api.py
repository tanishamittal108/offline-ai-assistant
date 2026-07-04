"""
api.py
======
FastAPI REST interface for the Offline Local AI Assistant.

Exposes the same engine (core/assistant.py) used by cli.py as HTTP
endpoints. No request ever leaves the machine -- this process talks
only to the local Ollama server on localhost:11434.

Run with:
    uvicorn api:app --reload --port 8000

Endpoints:
    GET  /health              -> liveness + Ollama connectivity check
    GET  /models               -> locally available Ollama models
    POST /generate              -> plain text generation
    POST /generate/structured   -> validated JSON generation (TaskSummary schema)
"""

from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from core.assistant import (
    check_ollama_running,
    generate,
    generate_structured,
    list_local_models,
)
from core.schemas import TaskSummary
from core.rag import (
    index_document,
    retrieve,
    build_rag_prompt,
    list_indexed_documents,
    clear_all_documents,
)

app = FastAPI(
    title="Offline Local AI Assistant API",
    description="REST interface over locally-served Ollama models. Fully offline.",
    version="1.0.0",
)

# Allow the React frontend (Vite dev server, default port 5173) to call this
# API from the browser. Restricted to localhost origins -- this API is meant
# to run entirely on one machine, never exposed to the public internet.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------

class GenerateRequest(BaseModel):
    model: str = Field(..., examples=["llama3.2:3b"])
    prompt: str = Field(..., examples=["Explain recursion in simple terms."])
    temperature: float = Field(0.7, ge=0.0, le=2.0)


class GenerateResponse(BaseModel):
    model: str
    text: str
    ttft_seconds: Optional[float]
    total_seconds: float
    tokens_per_second: Optional[float]
    prompt_tokens: int
    completion_tokens: int


class StructuredRequest(BaseModel):
    model: str = Field(..., examples=["mistral:7b"])
    task: str = Field(..., examples=["Summarize the key risks of autonomous AI agents."])
    temperature: float = Field(0.0, ge=0.0, le=2.0)
    max_retries: int = Field(1, ge=0, le=3)


class StructuredResponse(BaseModel):
    success: bool
    data: Optional[TaskSummary]
    error: Optional[str]
    attempts: int


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    ollama_up = check_ollama_running()
    return {
        "status": "ok" if ollama_up else "degraded",
        "ollama_reachable": ollama_up,
    }


@app.get("/models")
def models():
    if not check_ollama_running():
        raise HTTPException(status_code=503, detail="Ollama server is not reachable on localhost:11434")
    return {"models": list_local_models()}


@app.post("/generate", response_model=GenerateResponse)
def generate_endpoint(req: GenerateRequest):
    if not check_ollama_running():
        raise HTTPException(status_code=503, detail="Ollama server is not reachable on localhost:11434")

    try:
        result = generate(model=req.model, prompt=req.prompt, temperature=req.temperature)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {e}")

    return GenerateResponse(
        model=result.model,
        text=result.text,
        ttft_seconds=result.ttft_seconds,
        total_seconds=result.total_seconds,
        tokens_per_second=result.tokens_per_second,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
    )


@app.post("/generate/structured", response_model=StructuredResponse)
def generate_structured_endpoint(req: StructuredRequest):
    if not check_ollama_running():
        raise HTTPException(status_code=503, detail="Ollama server is not reachable on localhost:11434")

    result = generate_structured(
        model=req.model,
        task_description=req.task,
        schema=TaskSummary,
        temperature=req.temperature,
        max_retries=req.max_retries,
    )

    # Note: a failed structured generation is NOT an HTTP error -- it's a
    # valid, well-typed outcome the client should handle (success=False).
    # Reserving 5xx/4xx for actual infrastructure/request problems keeps
    # the API contract predictable for callers.
    return StructuredResponse(
        success=result.success,
        data=result.data,
        error=result.error,
        attempts=result.attempts,
    )


# ---------------------------------------------------------------------------
# RAG endpoints
# ---------------------------------------------------------------------------

class RagIndexRequest(BaseModel):
    file_path: str = Field(..., description="Absolute or relative path to the file to index")
    doc_id: Optional[str] = Field(None, description="Optional custom document ID")

class RagIndexResponse(BaseModel):
    doc_id: str
    chunks_indexed: int
    total_chars: int

class RagQueryRequest(BaseModel):
    model: str
    query: str
    temperature: float = Field(0.3, ge=0.0, le=2.0)
    top_k: int = Field(3, ge=1, le=10)
    use_rag: bool = True

class RagQueryResponse(BaseModel):
    answer: str
    chunks_used: int
    ttft_seconds: Optional[float]
    total_seconds: float
    tokens_per_second: Optional[float]
    rag_active: bool

@app.post("/rag/index", response_model=RagIndexResponse)
def rag_index(req: RagIndexRequest):
    try:
        result = index_document(req.file_path, doc_id=req.doc_id)
        return RagIndexResponse(
            doc_id=result["doc_id"],
            chunks_indexed=result["chunks_indexed"],
            total_chars=result["total_chars"],
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/rag/query", response_model=RagQueryResponse)
def rag_query(req: RagQueryRequest):
    if not check_ollama_running():
        raise HTTPException(status_code=503, detail="Ollama not reachable on localhost:11434")
    chunks = retrieve(req.query, top_k=req.top_k) if req.use_rag else []
    prompt = build_rag_prompt(req.query, chunks) if chunks else req.query
    try:
        result = generate(model=req.model, prompt=prompt, temperature=req.temperature)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {e}")
    return RagQueryResponse(
        answer=result.text,
        chunks_used=len(chunks),
        ttft_seconds=result.ttft_seconds,
        total_seconds=result.total_seconds,
        tokens_per_second=result.tokens_per_second,
        rag_active=len(chunks) > 0,
    )

@app.get("/rag/documents")
def rag_documents():
    return {"documents": list_indexed_documents()}

@app.delete("/rag/documents")
def rag_clear():
    count = clear_all_documents()
    return {"deleted_chunks": count}


@app.exception_handler(Exception)
def unhandled_exception_handler(_request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": f"Unhandled server error: {exc}"})
