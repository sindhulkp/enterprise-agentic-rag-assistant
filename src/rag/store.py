"""ChromaDB persistent vector store + in-memory chunk registry for BM25."""
from __future__ import annotations

from pathlib import Path

import chromadb
from chromadb.utils import embedding_functions
from langchain_core.documents import Document

from .config import Settings


_EMBEDDER_CACHE: dict = {}


def _embedding_function(settings: Settings):
    """Process-wide shared embedder: avoids reloading the ONNX model per
    session/store (important on 512 MB free-tier hosting)."""
    key = (settings.embedding_provider, settings.embedding_model)
    if key not in _EMBEDDER_CACHE:
        _EMBEDDER_CACHE[key] = _build_embedding_function(settings)
    return _EMBEDDER_CACHE[key]


def _build_embedding_function(settings: Settings):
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
    def __init__(self, settings: Settings, persist_dir: str | Path | None = None,
                 collection_name: str | None = None):
        self.settings = settings
        self.collection_name = collection_name or settings.collection_name
        self._query_embedding_cache: dict[str, list] = {}
        self.version = 0  # bumped on mutation; retriever caches key on it
        directory = Path(persist_dir) if persist_dir else settings.chroma_dir
        directory.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(directory))
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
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
        if new_docs:
            self.version += 1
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
        embedding = self._query_embedding_cache.get(query)
        if embedding is None:
            embedder = _embedding_function(self.settings)
            embedding = embedder([query])[0]
            if len(self._query_embedding_cache) >= 128:
                self._query_embedding_cache.clear()
            self._query_embedding_cache[query] = embedding
        result = self._collection.query(
            query_embeddings=[embedding],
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

    def document_counts(self) -> dict[str, int]:
        """{filename: chunk_count} for document management UI."""
        if self.count() == 0:
            return {}
        metadatas = self._collection.get(include=["metadatas"])["metadatas"]
        counts: dict[str, int] = {}
        for m in metadatas:
            counts[m["filename"]] = counts.get(m["filename"], 0) + 1
        return dict(sorted(counts.items()))

    def delete_document(self, filename: str) -> int:
        """Remove every chunk of one document. Returns chunks removed."""
        result = self._collection.get(where={"filename": filename})
        ids = result["ids"]
        if ids:
            self._collection.delete(ids=ids)
            self.version += 1
        return len(ids)

    def reset(self) -> None:
        self._client.delete_collection(self.collection_name)
        self.version += 1
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=_embedding_function(self.settings),
            metadata={"hnsw:space": "cosine"},
        )
