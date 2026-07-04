"""
core/rag.py
============
RAG (Retrieval-Augmented Generation) engine using:
  - ChromaDB  : local vector database (no cloud, no API key)
  - sentence-transformers : local embedding model (also fully offline)
  - pypdf     : PDF text extraction

Flow:
  1. User uploads a document (PDF or .txt)
  2. Document is split into overlapping chunks
  3. Each chunk is embedded (converted to a vector) using a local model
  4. Vectors are stored in ChromaDB on disk
  5. When user asks a question:
       a. Question is embedded using the same local model
       b. ChromaDB finds the most similar chunks (vector search)
       c. Those chunks are injected into the prompt as context
       d. Ollama model answers using that context
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Optional

import chromadb
from chromadb.utils import embedding_functions
from pypdf import PdfReader

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

CHROMA_DIR = Path(__file__).parent.parent / "chroma_db"
COLLECTION_NAME = "rag_documents"

# DefaultEmbeddingFunction uses ChromaDB's built-in ONNX model (all-MiniLM-L6-v2
# via onnxruntime) -- fully local, no PyTorch dependency, works on Windows.
CHUNK_SIZE = 500        # characters per chunk
CHUNK_OVERLAP = 100     # overlap between chunks (so context isn't cut off)
TOP_K = 3               # how many chunks to retrieve per query


# ---------------------------------------------------------------------------
# ChromaDB client (singleton -- reuse across calls)
# ---------------------------------------------------------------------------

_client: Optional[chromadb.PersistentClient] = None
_collection = None
_embed_fn = None


def _get_collection():
    global _client, _collection, _embed_fn
    if _collection is None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        # Use ChromaDB's built-in ONNX-based embedding function instead of
        # sentence-transformers directly -- avoids the PyTorch/fbgemm.dll
        # Windows DLL issue while still running fully locally (no API calls).
        _embed_fn = embedding_functions.DefaultEmbeddingFunction()
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        _collection = _client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=_embed_fn,
        )
    return _collection


# ---------------------------------------------------------------------------
# Document loading
# ---------------------------------------------------------------------------

def load_pdf(path: str) -> str:
    """Extract all text from a PDF file."""
    reader = PdfReader(path)
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text.strip())
    return "\n\n".join(pages)


def load_txt(path: str) -> str:
    """Load plain text file."""
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def load_document(path: str) -> str:
    """Auto-detect file type and load text."""
    ext = Path(path).suffix.lower()
    if ext == ".pdf":
        return load_pdf(path)
    elif ext in (".txt", ".md", ".csv"):
        return load_txt(path)
    else:
        raise ValueError(f"Unsupported file type: {ext}. Supported: .pdf, .txt, .md, .csv")


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """
    Split text into overlapping chunks of roughly `chunk_size` characters.
    Tries to split on sentence boundaries ('. ') to avoid cutting mid-sentence,
    with a hard character-based fallback.
    """
    # Normalize whitespace
    text = re.sub(r"\s+", " ", text).strip()

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        if end >= len(text):
            chunks.append(text[start:])
            break

        # Try to find a sentence boundary near the chunk end
        boundary = text.rfind(". ", start, end)
        if boundary != -1 and boundary > start + chunk_size // 2:
            end = boundary + 1  # include the period

        chunks.append(text[start:end].strip())
        start = end - overlap  # overlap with next chunk

    return [c for c in chunks if len(c) > 50]  # skip tiny fragments


# ---------------------------------------------------------------------------
# Indexing
# ---------------------------------------------------------------------------

def index_document(path: str, doc_id: Optional[str] = None) -> dict:
    """
    Load, chunk, and store a document in ChromaDB.
    Returns a summary dict with how many chunks were stored.

    doc_id: optional identifier (defaults to the filename). If a document
    with the same doc_id was previously indexed, its old chunks are deleted
    first so re-indexing replaces rather than duplicates.
    """
    if doc_id is None:
        doc_id = Path(path).name

    text = load_document(path)
    chunks = chunk_text(text)

    collection = _get_collection()

    # Delete old chunks for this document (idempotent re-indexing)
    existing = collection.get(where={"doc_id": doc_id})
    if existing["ids"]:
        collection.delete(ids=existing["ids"])

    # Build IDs and metadata
    ids = [f"{doc_id}::chunk_{i}" for i in range(len(chunks))]
    metadatas = [{"doc_id": doc_id, "chunk_index": i, "source": path} for i in range(len(chunks))]

    collection.add(documents=chunks, ids=ids, metadatas=metadatas)

    return {
        "doc_id": doc_id,
        "source": path,
        "chunks_indexed": len(chunks),
        "total_chars": len(text),
    }


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------

def retrieve(query: str, top_k: int = TOP_K, doc_id: Optional[str] = None) -> list[dict]:
    """
    Find the `top_k` most relevant chunks for a query.
    Optionally filter to a specific document (doc_id).
    Returns a list of dicts with 'text', 'doc_id', 'chunk_index', 'distance'.
    """
    collection = _get_collection()

    if collection.count() == 0:
        return []

    where = {"doc_id": doc_id} if doc_id else None

    results = collection.query(
        query_texts=[query],
        n_results=min(top_k, collection.count()),
        where=where,
    )

    chunks = []
    for i, doc in enumerate(results["documents"][0]):
        meta = results["metadatas"][0][i]
        dist = results["distances"][0][i]
        chunks.append({
            "text": doc,
            "doc_id": meta.get("doc_id", ""),
            "chunk_index": meta.get("chunk_index", i),
            "distance": round(dist, 4),
        })
    return chunks


# ---------------------------------------------------------------------------
# RAG prompt builder
# ---------------------------------------------------------------------------

def build_rag_prompt(query: str, chunks: list[dict]) -> str:
    """
    Inject retrieved chunks as context into a prompt that instructs
    the model to answer ONLY from the provided context.
    """
    if not chunks:
        return query  # no context available, fall back to plain prompt

    context_parts = []
    for i, chunk in enumerate(chunks, 1):
        context_parts.append(f"[Source {i} — {chunk['doc_id']}]\n{chunk['text']}")

    context_str = "\n\n---\n\n".join(context_parts)

    return f"""You are a helpful assistant. Answer the user's question using ONLY the context provided below.
If the answer cannot be found in the context, say "I couldn't find this in the provided documents."
Do not use your general knowledge -- only use what's in the context.

CONTEXT:
{context_str}

USER QUESTION: {query}

ANSWER:"""


# ---------------------------------------------------------------------------
# Convenience: list indexed documents
# ---------------------------------------------------------------------------

def list_indexed_documents() -> list[str]:
    """Return unique doc_ids currently in the vector store."""
    collection = _get_collection()
    if collection.count() == 0:
        return []
    all_meta = collection.get()["metadatas"]
    seen = []
    for m in all_meta:
        doc_id = m.get("doc_id", "")
        if doc_id and doc_id not in seen:
            seen.append(doc_id)
    return seen


def clear_all_documents() -> int:
    """Delete everything from the vector store. Returns count of deleted chunks."""
    collection = _get_collection()
    count = collection.count()
    if count > 0:
        all_ids = collection.get()["ids"]
        collection.delete(ids=all_ids)
    return count
