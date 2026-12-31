"""Hybrid retrieval: semantic (ChromaDB) + keyword (BM25), merged with
reciprocal rank fusion (RRF)."""
from __future__ import annotations

import re

from rank_bm25 import BM25Okapi

from .security import detect_injection
from .store import DocumentStore

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


class HybridRetriever:
    def __init__(self, store: DocumentStore):
        self.store = store
        self._bm25: BM25Okapi | None = None
        self._chunks: list[dict] = []
        self._search_cache: dict = {}
        self._cached_version = -1
        self.refresh()

    def refresh(self) -> None:
        if getattr(self.store, "version", 0) == self._cached_version and self._chunks:
            return
        self._cached_version = getattr(self.store, "version", 0)
        self._search_cache.clear()
        self._chunks = self.store.all_chunks()
        if self._chunks:
            self._bm25 = BM25Okapi([tokenize(c["text"]) for c in self._chunks])
        else:
            self._bm25 = None

    def keyword_search(self, query: str, top_k: int) -> list[dict]:
        if not self._bm25:
            return []
        scores = self._bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        hits = []
        for i in ranked[:top_k]:
            if scores[i] <= 0:
                continue
            chunk = self._chunks[i]
            hits.append(
                {
                    "text": chunk["text"],
                    "metadata": chunk["metadata"],
                    "keyword_score": round(float(scores[i]), 4),
                }
            )
        return hits

    def search(self, query: str, top_k: int = 5, pool: int = 10) -> list[dict]:
        """Merge semantic and keyword rankings with RRF (k=60).

        Each result carries semantic_score / keyword_score (whichever
        retrievers found it), the fused rrf_score, its rank, and any
        prompt-injection flags detected in the chunk text.
        """
        self.refresh()
        cache_key = (query, top_k, pool, self._cached_version)
        if cache_key in self._search_cache:
            return [dict(c) for c in self._search_cache[cache_key]]
        semantic = self.store.semantic_search(query, pool)
        keyword = self.keyword_search(query, pool)

        merged: dict[str, dict] = {}
        for rank, hit in enumerate(semantic, start=1):
            entry = merged.setdefault(
                hit["metadata"]["chunk_id"],
                {"text": hit["text"], "metadata": hit["metadata"],
                 "semantic_score": None, "keyword_score": None, "rrf_score": 0.0},
            )
            entry["semantic_score"] = hit["semantic_score"]
            entry["rrf_score"] += 1.0 / (60 + rank)
        for rank, hit in enumerate(keyword, start=1):
            entry = merged.setdefault(
                hit["metadata"]["chunk_id"],
                {"text": hit["text"], "metadata": hit["metadata"],
                 "semantic_score": None, "keyword_score": None, "rrf_score": 0.0},
            )
            entry["keyword_score"] = hit["keyword_score"]
            entry["rrf_score"] += 1.0 / (60 + rank)

        results = sorted(merged.values(), key=lambda e: e["rrf_score"], reverse=True)
        for rank, entry in enumerate(results[:top_k], start=1):
            entry["rank"] = rank
            entry["rrf_score"] = round(entry["rrf_score"], 6)
            entry["injection_flags"] = detect_injection(entry["text"])
        final = results[:top_k]
        self._search_cache[cache_key] = [dict(c) for c in final]
        return final
