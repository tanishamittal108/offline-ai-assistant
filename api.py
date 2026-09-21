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
    title="Offline AI Assistant API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class GenerateRequest(BaseModel):
    model: str = "llama3"
    prompt: str = Field(..., min_length=1)
    temperature: float = Field(0.7, ge=0.0, le=2.0)


class GenerateResponse(BaseModel):
    model: str
    text: str
    ttft_seconds: Optional[float] = None
    total_seconds: float
    tokens_per_second: Optional[float] = None
    prompt_tokens: int = 0
    completion_tokens: int = 0


class StructuredRequest(BaseModel):
    model: str = "llama3"
    task: str = Field(..., min_length=1)
    temperature: float = Field(0.0, ge=0.0, le=2.0)
    max_retries: int = Field(1, ge=0, le=3)


class StructuredResponse(BaseModel):
    success: bool
    data: Optional[TaskSummary] = None
    error: Optional[str] = None
    attempts: int = 1


class RagIndexRequest(BaseModel):
    file_path: str
    doc_id: Optional[str] = None


class RagIndexResponse(BaseModel):
    doc_id: str
    chunks_indexed: int
    total_chars: int


class RagQueryRequest(BaseModel):
    model: str = "llama3"
    query: str
    temperature: float = Field(0.3, ge=0.0, le=2.0)
    top_k: int = Field(3, ge=1, le=10)
    use_rag: bool = True


class RagQueryResponse(BaseModel):
    answer: str
    chunks_used: int
    ttft_seconds: Optional[float] = None
    total_seconds: float
    tokens_per_second: Optional[float] = None
    rag_active: bool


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
        raise HTTPException(status_code=503, detail="Ollama service is not reachable on localhost:11434")
    return {"models": list_local_models()}


@app.post("/generate", response_model=GenerateResponse)
def handle_generate(req: GenerateRequest):
    if not check_ollama_running():
        raise HTTPException(status_code=503, detail="Ollama service is not reachable on localhost:11434")

    try:
        result = generate(model=req.model, prompt=req.prompt, temperature=req.temperature)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation error: {e}")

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
def handle_generate_structured(req: StructuredRequest):
    if not check_ollama_running():
        raise HTTPException(status_code=503, detail="Ollama service is not reachable on localhost:11434")

    result = generate_structured(
        model=req.model,
        task_description=req.task,
        schema=TaskSummary,
        temperature=req.temperature,
        max_retries=req.max_retries,
    )

    return StructuredResponse(
        success=result.success,
        data=result.data,
        error=result.error,
        attempts=result.attempts,
    )


@app.post("/rag/index", response_model=RagIndexResponse)
def handle_rag_index(req: RagIndexRequest):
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
def handle_rag_query(req: RagQueryRequest):
    if not check_ollama_running():
        raise HTTPException(status_code=503, detail="Ollama service is not reachable on localhost:11434")

    chunks = retrieve(req.query, top_k=req.top_k) if req.use_rag else []
    prompt = build_rag_prompt(req.query, chunks) if chunks else req.query

    try:
        result = generate(model=req.model, prompt=prompt, temperature=req.temperature)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inference error: {e}")

    return RagQueryResponse(
        answer=result.text,
        chunks_used=len(chunks),
        ttft_seconds=result.ttft_seconds,
        total_seconds=result.total_seconds,
        tokens_per_second=result.tokens_per_second,
        rag_active=len(chunks) > 0,
    )


@app.get("/rag/documents")
def handle_list_documents():
    return {"documents": list_indexed_documents()}


@app.delete("/rag/documents")
def handle_clear_documents():
    count = clear_all_documents()
    return {"deleted_chunks": count}


@app.exception_handler(Exception)
def unhandled_exception_handler(_request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": f"Internal server error: {exc}"})