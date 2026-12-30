"""Text chunking with overlap, preserving page-level metadata."""
from __future__ import annotations

import hashlib
import re

from langchain_core.documents import Document


def split_text(text: str, chunk_size: int = 900, overlap: int = 150) -> list[str]:
    """Split text into overlapping chunks, preferring paragraph/sentence breaks."""
    text = re.sub(r"\n{3,}", "\n\n", text.strip())
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            # Prefer to break at a paragraph, then sentence, then word boundary.
            window = text[start:end]
            for sep in ("\n\n", ". ", "\n", " "):
                idx = window.rfind(sep)
                if idx > chunk_size * 0.5:
                    end = start + idx + len(sep)
                    break
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def chunk_pages(
    pages: list[tuple[int, str]],
    filename: str,
    chunk_size: int = 900,
    overlap: int = 150,
) -> list[Document]:
    """Chunk (page_number, page_text) pairs into Documents with metadata.

    Every chunk carries filename, page and a stable chunk_id so answers can
    cite [filename, p.N] precisely.
    """
    documents: list[Document] = []
    counter = 0
    for page_number, page_text in pages:
        for piece in split_text(page_text, chunk_size, overlap):
            digest = hashlib.sha1(
                f"{filename}:{page_number}:{counter}:{piece[:80]}".encode()
            ).hexdigest()[:10]
            documents.append(
                Document(
                    page_content=piece,
                    metadata={
                        "filename": filename,
                        "page": page_number,
                        "chunk_id": f"{filename}#p{page_number}-{counter}-{digest}",
                        "chunk_index": counter,
                    },
                )
            )
            counter += 1
    return documents
