from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import chromadb
from chromadb.utils import embedding_functions
from pypdf import PdfReader

CHROMA_DIR = Path(__file__).parent.parent / "chroma_db"
COLLECTION_NAME = "rag_documents"

CHUNK_SIZE = 500
CHUNK_OVERLAP = 100
TOP_K = 3

_client: Optional[chromadb.PersistentClient] = None
_collection = None
_embed_fn = None


def _get_collection():
    global _client, _collection, _embed_fn
    if _collection is None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _embed_fn = embedding_functions.DefaultEmbeddingFunction()
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        _collection = _client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=_embed_fn,
        )
    return _collection


def load_pdf(path: str) -> str:
    reader = PdfReader(path)
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text.strip())
    return "\n\n".join(pages)


def load_txt(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def load_document(path: str) -> str:
    ext = Path(path).suffix.lower()
    if ext == ".pdf":
        return load_pdf(path)
    elif ext in (".txt", ".md", ".csv"):
        return load_txt(path)
    raise ValueError(f"Unsupported file type: {ext}. Supported: .pdf, .txt, .md, .csv")


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size
        if end >= len(text):
            chunks.append(text[start:])
            break

        boundary = text.rfind(". ", start, end)
        if boundary != -1 and boundary > start + chunk_size // 2:
            end = boundary + 1

        chunks.append(text[start:end].strip())
        start = end - overlap

    return [c for c in chunks if len(c) > 50]


def index_document(path: str, doc_id: Optional[str] = None) -> dict:
    if doc_id is None:
        doc_id = Path(path).name

    text = load_document(path)
    chunks = chunk_text(text)

    if not chunks:
        return {"doc_id": doc_id, "source": path, "chunks_indexed": 0, "total_chars": len(text)}

    collection = _get_collection()

    existing = collection.get(where={"doc_id": doc_id})
    if existing and existing.get("ids"):
        collection.delete(ids=existing["ids"])

    ids = [f"{doc_id}::chunk_{i}" for i in range(len(chunks))]
    metadatas = [{"doc_id": doc_id, "chunk_index": i, "source": path} for i in range(len(chunks))]

    collection.add(documents=chunks, ids=ids, metadatas=metadatas)

    return {
        "doc_id": doc_id,
        "source": path,
        "chunks_indexed": len(chunks),
        "total_chars": len(text),
    }


def retrieve(query: str, top_k: int = TOP_K, doc_id: Optional[str] = None) -> list[dict]:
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
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    for i, doc in enumerate(docs):
        meta = metas[i] if i < len(metas) else {}
        dist = distances[i] if i < len(distances) else 0.0
        chunks.append({
            "text": doc,
            "doc_id": meta.get("doc_id", ""),
            "chunk_index": meta.get("chunk_index", i),
            "distance": round(dist, 4),
        })
    return chunks


def build_rag_prompt(query: str, chunks: list[dict]) -> str:
    if not chunks:
        return query

    context_parts = []
    for i, chunk in enumerate(chunks, 1):
        context_parts.append(f"[Source {i} - {chunk['doc_id']}]\n{chunk['text']}")

    context_str = "\n\n---\n\n".join(context_parts)

    return f"""You are a helpful assistant. Answer the user's question using ONLY the context provided below.
If the answer cannot be found in the context, say "I couldn't find this in the provided documents."
Do not use your general knowledge -- only use what's in the context.

CONTEXT:
{context_str}

USER QUESTION: {query}

ANSWER:"""


def list_indexed_documents() -> list[str]:
    collection = _get_collection()
    if collection.count() == 0:
        return []
    all_meta = collection.get().get("metadatas", [])
    seen = []
    for m in all_meta:
        doc_id = m.get("doc_id", "")
        if doc_id and doc_id not in seen:
            seen.append(doc_id)
    return seen


def clear_all_documents() -> int:
    collection = _get_collection()
    count = collection.count()
    if count > 0:
        all_ids = collection.get().get("ids", [])
        if all_ids:
            collection.delete(ids=all_ids)
    return count