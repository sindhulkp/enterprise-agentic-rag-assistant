"""ChromaDB persistent vector store + in-memory chunk registry for BM25."""
from __future__ import annotations

from pathlib import Path

import chromadb
from chromadb.utils import embedding_functions
from langchain_core.documents import Document

from .config import Settings


def _embedding_function(settings: Settings):
    if settings.embedding_provider == "openai":
        import os

        return embedding_functions.OpenAIEmbeddingFunction(
            api_key=os.environ["OPENAI_API_KEY"],
            model_name=settings.embedding_model,
        )
    # Local default: all-MiniLM-L6-v2 via ONNX. Free, offline after the
    # one-time model download, and keeps document text on this machine.
    return embedding_functions.DefaultEmbeddingFunction()


class DocumentStore:
    def __init__(self, settings: Settings, persist_dir: str | Path | None = None):
        self.settings = settings
        directory = Path(persist_dir) if persist_dir else settings.chroma_dir
        directory.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(directory))
        self._collection = self._client.get_or_create_collection(
            name=settings.collection_name,
            embedding_function=_embedding_function(settings),
            metadata={"hnsw:space": "cosine"},
        )

    def add_documents(self, documents: list[Document]) -> int:
        if not documents:
            return 0
        ids = [doc.metadata["chunk_id"] for doc in documents]
        # Re-adding the same file replaces its chunks instead of duplicating.
        existing = set(self._collection.get(ids=ids)["ids"])
        new_docs = [d for d in documents if d.metadata["chunk_id"] not in existing]
        if new_docs:
            self._collection.add(
                ids=[d.metadata["chunk_id"] for d in new_docs],
                documents=[d.page_content for d in new_docs],
                metadatas=[d.metadata for d in new_docs],
            )
        return len(new_docs)

    def count(self) -> int:
        return self._collection.count()

    def filenames(self) -> list[str]:
        if self.count() == 0:
            return []
        metadatas = self._collection.get(include=["metadatas"])["metadatas"]
        return sorted({m["filename"] for m in metadatas})

    def all_chunks(self) -> list[dict]:
        if self.count() == 0:
            return []
        result = self._collection.get(include=["documents", "metadatas"])
        return [
            {"text": text, "metadata": meta}
            for text, meta in zip(result["documents"], result["metadatas"])
        ]

    def semantic_search(self, query: str, top_k: int) -> list[dict]:
        if self.count() == 0:
            return []
        result = self._collection.query(
            query_texts=[query],
            n_results=min(top_k, self.count()),
            include=["documents", "metadatas", "distances"],
        )
        hits = []
        for text, meta, distance in zip(
            result["documents"][0], result["metadatas"][0], result["distances"][0]
        ):
            hits.append(
                {
                    "text": text,
                    "metadata": meta,
                    "semantic_score": round(1.0 - float(distance), 4),
                }
            )
        return hits

    def reset(self) -> None:
        self._client.delete_collection(self.settings.collection_name)
        self._collection = self._client.get_or_create_collection(
            name=self.settings.collection_name,
            embedding_function=_embedding_function(self.settings),
            metadata={"hnsw:space": "cosine"},
        )
