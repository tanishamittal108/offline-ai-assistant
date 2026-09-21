from __future__ import annotations

import argparse
import sys

from core.assistant import check_ollama_running, generate
from core.rag import (
    build_rag_prompt,
    clear_all_documents,
    index_document,
    list_indexed_documents,
    retrieve,
)


def _ensure_ollama():
    if not check_ollama_running():
        print("Error: Ollama service is not running at http://localhost:11434.")
        sys.exit(1)


def cmd_index(args: argparse.Namespace) -> None:
    print(f"Indexing document: {args.file}")
    try:
        result = index_document(args.file)
        print(f"Successfully indexed document '{result['doc_id']}'.")
        print(f"Chunks stored: {result['chunks_indexed']} | Characters: {result['total_chars']}")
    except Exception as e:
        print(f"Indexing failed: {e}")
        sys.exit(1)


def cmd_ask(args: argparse.Namespace) -> None:
    _ensure_ollama()

    query = args.query
    use_rag = not args.no_rag

    chunks = []
    if use_rag:
        chunks = retrieve(query, top_k=args.top_k)
        if not chunks:
            print("No matching document chunks found in index. Falling back to plain generation.\n")
            use_rag = False
        else:
            print(f"Retrieved {len(chunks)} relevant context chunk(s):")
            for i, c in enumerate(chunks, 1):
                preview = c["text"].replace("\n", " ")[:90]
                print(f"  [{i}] {c['doc_id']} (dist: {c['distance']}) -> {preview}...")
            print()

    prompt = build_rag_prompt(query, chunks) if use_rag else query

    print(f"Model: {args.model} | RAG: {'ON' if use_rag else 'OFF'}")
    print("-" * 50)

    result = generate(model=args.model, prompt=prompt, temperature=args.temperature)
    print(result.text)
    print("-" * 50)
    print(f"Latency: {result.total_seconds}s | Speed: {result.tokens_per_second} tokens/sec")


def cmd_list(_args: argparse.Namespace) -> None:
    docs = list_indexed_documents()
    if not docs:
        print("No documents indexed in vector store.")
        return
    print(f"Indexed Documents ({len(docs)}):")
    for d in docs:
        print(f"  - {d}")


def cmd_clear(_args: argparse.Namespace) -> None:
    count = clear_all_documents()
    print(f"Cleared {count} chunk(s) from vector store.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rag_cli.py", description="Offline Document RAG CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_index = sub.add_parser("index", help="Index a document (PDF, TXT, MD, CSV)")
    p_index.add_argument("--file", required=True, help="Path to the document file")
    p_index.set_defaults(func=cmd_index)

    p_ask = sub.add_parser("ask", help="Query the assistant using document context")
    p_ask.add_argument("--query", required=True, help="Question to ask")
    p_ask.add_argument("--model", default="llama3", help="Model name (default: llama3)")
    p_ask.add_argument("--temperature", type=float, default=0.3)
    p_ask.add_argument("--top-k", type=int, default=3, help="Number of chunks to retrieve")
    p_ask.add_argument("--no-rag", action="store_true", help="Bypass RAG and run plain LLM inference")
    p_ask.set_defaults(func=cmd_ask)

    p_list = sub.add_parser("list", help="List all indexed document IDs")
    p_list.set_defaults(func=cmd_list)

    p_clear = sub.add_parser("clear", help="Clear all documents from the vector store")
    p_clear.set_defaults(func=cmd_clear)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()