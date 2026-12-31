"""Render an exact PDF page for citation viewing (PyMuPDF)."""
from __future__ import annotations

from pathlib import Path


def render_pdf_page(source: bytes | str | Path, page: int, zoom: float = 1.6) -> bytes:
    """Return PNG bytes of the 1-based page. Raises ValueError if invalid."""
    import fitz

    if isinstance(source, (bytes, bytearray)):
        doc = fitz.open(stream=bytes(source), filetype="pdf")
    else:
        doc = fitz.open(str(source))
    with doc:
        if page < 1 or page > len(doc):
            raise ValueError(f"Page {page} out of range (1-{len(doc)}).")
        pixmap = doc[page - 1].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        return pixmap.tobytes("png")


def pdf_page_text(source: bytes | str | Path, page: int) -> str:
    import fitz

    if isinstance(source, (bytes, bytearray)):
        doc = fitz.open(stream=bytes(source), filetype="pdf")
    else:
        doc = fitz.open(str(source))
    with doc:
        if page < 1 or page > len(doc):
            raise ValueError(f"Page {page} out of range (1-{len(doc)}).")
        return doc[page - 1].get_text()
