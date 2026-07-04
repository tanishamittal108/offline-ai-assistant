#!/usr/bin/env python3
"""
rag_cli.py
===========
Command-line interface for the RAG (Retrieval-Augmented Generation) feature.

Usage:
    # Index a document
    python rag_cli.py index --file path/to/document.pdf

    # Ask a question using RAG (retrieves context from indexed docs)
    python rag_cli.py ask --model llama3.2:3b --query "What is the main topic?"

    # Ask without RAG (plain generation, for comparison)
    python rag_cli.py ask --model llama3.2:3b --query "What is AI?" --no-rag

    # List all indexed documents
    python rag_cli.py list

    # Clear all indexed documents
    python rag_cli.py clear
"""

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


def cmd_index(args: argparse.Namespace) -> None:
    print(f"Indexing: {args.file}")
    print("(First run downloads the embedding model ~90MB -- subsequent runs are instant)")
    result = index_document(args.file)
    print(f"\nIndexed successfully:")
    print(f"  Document ID : {result['doc_id']}")
    print(f"  Chunks      : {result['chunks_indexed']}")
    print(f"  Total chars : {result['total_chars']:,}")


def cmd_ask(args: argparse.Namespace) -> None:
    if not check_ollama_running():
        print("ERROR: Ollama is not reachable. Start it with: ollama serve")
        sys.exit(1)

    query = args.query
    use_rag = not args.no_rag

    if use_rag:
        chunks = retrieve(query, top_k=args.top_k)
        if not chunks:
            print("No documents indexed yet. Run: python rag_cli.py index --file <path>")
            print("Falling back to plain generation...\n")
            use_rag = False
        else:
            print(f"Retrieved {len(chunks)} relevant chunks:")
            for i, c in enumerate(chunks, 1):
                print(f"  [{i}] {c['doc_id']} (distance={c['distance']}) — {c['text'][:80]}...")
            print()

    if use_rag:
        prompt = build_rag_prompt(query, chunks)
    else:
        prompt = query

    print(f"Model: {args.model}  |  RAG: {'ON' if use_rag else 'OFF'}")
    print("-" * 60)

    result = generate(model=args.model, prompt=prompt, temperature=args.temperature)
    print(result.text)
    print("-" * 60)
    if result.ttft_seconds:
        print(f"TTFT: {result.ttft_seconds:.3f}s")
    print(f"Total latency: {result.total_seconds:.3f}s")
    if result.tokens_per_second:
        print(f"Throughput: {result.tokens_per_second:.1f} tokens/sec")


def cmd_list(_args: argparse.Namespace) -> None:
    docs = list_indexed_documents()
    if not docs:
        print("No documents indexed yet. Run: python rag_cli.py index --file <path>")
        return
    print(f"{len(docs)} document(s) indexed:")
    for d in docs:
        print(f"  - {d}")


def cmd_clear(_args: argparse.Namespace) -> None:
    count = clear_all_documents()
    print(f"Cleared {count} chunks from the vector store.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rag_cli.py",
        description="RAG CLI -- index documents and ask questions grounded in your own files",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_index = sub.add_parser("index", help="Index a document into the vector store")
    p_index.add_argument("--file", required=True, help="Path to PDF, TXT, MD, or CSV file")
    p_index.set_defaults(func=cmd_index)

    p_ask = sub.add_parser("ask", help="Ask a question (with optional RAG context)")
    p_ask.add_argument("--model", required=True, help="e.g. llama3.2:3b")
    p_ask.add_argument("--query", required=True, help="Your question")
    p_ask.add_argument("--temperature", type=float, default=0.3)
    p_ask.add_argument("--top-k", type=int, default=3, help="Number of chunks to retrieve")
    p_ask.add_argument("--no-rag", action="store_true", help="Skip retrieval, plain generation")
    p_ask.set_defaults(func=cmd_ask)

    p_list = sub.add_parser("list", help="List all indexed documents")
    p_list.set_defaults(func=cmd_list)

    p_clear = sub.add_parser("clear", help="Clear all indexed documents")
    p_clear.set_defaults(func=cmd_clear)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
