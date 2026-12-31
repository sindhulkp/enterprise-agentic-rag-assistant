from pathlib import Path

import pytest
from langchain_core.documents import Document

from rag.config import Settings
from rag.pageview import pdf_page_text, render_pdf_page
from rag.store import DocumentStore

ROOT = Path(__file__).resolve().parents[1]

def test_document_counts_and_delete(tmp_path):
    store = DocumentStore(Settings(llm_provider="mock"), persist_dir=tmp_path / "c")
    store.add_documents([
        Document(page_content="Leave is 20 days.", metadata={
            "filename": "a.pdf", "page": 1, "chunk_id": "a#1", "chunk_index": 0}),
        Document(page_content="Expenses in 30 days.", metadata={
            "filename": "b.pdf", "page": 1, "chunk_id": "b#1", "chunk_index": 0}),
    ])
    assert store.document_counts() == {"a.pdf": 1, "b.pdf": 1}
    assert store.delete_document("a.pdf") == 1
    assert store.document_counts() == {"b.pdf": 1}

def test_render_sample_pdf_page():
    png = render_pdf_page(ROOT / "sample_data" / "leave_policy.pdf", 1)
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 5000
    assert "20 days" in pdf_page_text(ROOT / "sample_data" / "leave_policy.pdf", 1)
    with pytest.raises(ValueError):
        render_pdf_page(ROOT / "sample_data" / "leave_policy.pdf", 99)
