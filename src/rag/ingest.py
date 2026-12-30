"""Document loading: PDF (PyMuPDF, page numbers kept), .txt and .md."""
from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

from .chunking import chunk_pages

SUPPORTED_SUFFIXES = {".pdf", ".txt", ".md"}


def extract_pages(path: Path) -> list[tuple[int, str]]:
    """Return [(page_number, text), ...]. Text files are a single page 1,
    split into pseudo-pages on form feeds if present."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        import fitz  # PyMuPDF

        pages: list[tuple[int, str]] = []
        with fitz.open(path) as doc:
            for i, page in enumerate(doc, start=1):
                pages.append((i, page.get_text()))
        return pages
    if suffix in {".txt", ".md"}:
        raw = path.read_text(encoding="utf-8", errors="replace")
        parts = raw.split("\f")
        return [(i + 1, part) for i, part in enumerate(parts)]
    raise ValueError(f"Unsupported file type: {path.name} (use PDF, .txt or .md)")


def load_document(
    path: str | Path, chunk_size: int = 900, overlap: int = 150
) -> list[Document]:
    path = Path(path)
    pages = extract_pages(path)
    return chunk_pages(pages, path.name, chunk_size, overlap)


def load_directory(
    directory: str | Path, chunk_size: int = 900, overlap: int = 150
) -> list[Document]:
    directory = Path(directory)
    documents: list[Document] = []
    for path in sorted(directory.iterdir()):
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES \
                and path.name.lower() != "readme.md":
            documents.extend(load_document(path, chunk_size, overlap))
    return documents
