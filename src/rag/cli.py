"""Command-line interface: ingest documents and ask questions.

Examples:
    python -m rag.cli ingest sample_data
    python -m rag.cli ask "How many annual leave days do I get?"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rag.agent import RAGAgent
from rag.config import Settings
from rag.ingest import load_directory, load_document
from rag.llm import LLMClient
from rag.retrieval import HybridRetriever
from rag.store import DocumentStore


def main() -> int:
    parser = argparse.ArgumentParser(description="Enterprise Agentic RAG Assistant")
    sub = parser.add_subparsers(dest="command", required=True)
    ingest = sub.add_parser("ingest", help="Index a file or folder of documents")
    ingest.add_argument("path")
    ask = sub.add_parser("ask", help="Ask a question")
    ask.add_argument("question")
    ask.add_argument("--trace", action="store_true", help="Print the agent trace")
    sub.add_parser("status", help="Show index status")
    args = parser.parse_args()

    settings = Settings()
    store = DocumentStore(settings)

    if args.command == "ingest":
        path = Path(args.path)
        docs = (
            load_directory(path, settings.chunk_size, settings.chunk_overlap)
            if path.is_dir()
            else load_document(path, settings.chunk_size, settings.chunk_overlap)
        )
        added = store.add_documents(docs)
        print(f"Indexed {added} new chunks ({store.count()} total) "
              f"from {len(store.filenames())} files.")
        return 0

    if args.command == "status":
        print(f"Chunks: {store.count()}")
        for name in store.filenames():
            print(f"  - {name}")
        return 0

    agent = RAGAgent(HybridRetriever(store), LLMClient(settings), settings)
    result = agent.ask(args.question)
    print(result["answer"])
    print(f"\n[{result['provider']}/{result['model']} | "
          f"{result['latency_seconds']}s | retries: {result['retries']}]")
    if args.trace:
        print(json.dumps(result["trace"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
