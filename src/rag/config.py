"""Configuration, read from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional at runtime
    pass

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROVIDER_DEFAULTS = {
    # provider: (base_url, default chat model, api key env var)
    "openai": (None, "gpt-4o-mini", "OPENAI_API_KEY"),
    "gemini": (
        "https://generativelanguage.googleapis.com/v1beta/openai/",
        "gemini-3-flash-preview",
        "GEMINI_API_KEY",
    ),
    "mock": (None, "mock-extractive", None),
}


@dataclass
class Settings:
    llm_provider: str = os.getenv("LLM_PROVIDER", "openai").lower()
    llm_model: str | None = os.getenv("LLM_MODEL") or None
    embedding_provider: str = os.getenv("EMBEDDING_PROVIDER", "local").lower()
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    chroma_dir: Path = Path(os.getenv("CHROMA_DIR", PROJECT_ROOT / "chroma_db"))
    collection_name: str = os.getenv("CHROMA_COLLECTION", "company_documents")
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "900"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "150"))
    top_k: int = int(os.getenv("TOP_K", "5"))
    max_retries: int = int(os.getenv("MAX_RETRIES", "2"))
    # Performance / safety tuning (documented in README)
    llm_timeout_seconds: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "20"))
    weak_semantic_threshold: float = float(os.getenv("WEAK_SEMANTIC_THRESHOLD", "0.35"))
    strong_semantic_threshold: float = float(os.getenv("STRONG_SEMANTIC_THRESHOLD", "0.45"))
    max_upload_files: int = int(os.getenv("MAX_UPLOAD_FILES", "5"))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "10"))
    max_queries_per_minute: int = int(os.getenv("MAX_QUERIES_PER_MINUTE", "10"))

    @property
    def resolved_model(self) -> str:
        if self.llm_model:
            return self.llm_model
        return PROVIDER_DEFAULTS[self.llm_provider][1]

    @property
    def base_url(self) -> str | None:
        return PROVIDER_DEFAULTS[self.llm_provider][0]

    @property
    def api_key(self) -> str | None:
        env_var = PROVIDER_DEFAULTS[self.llm_provider][2]
        return os.getenv(env_var) if env_var else None
