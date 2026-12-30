import pytest
from langchain_core.documents import Document

from rag.config import Settings
from rag.retrieval import HybridRetriever, tokenize
from rag.store import DocumentStore


def make_doc(text, filename, page=1, idx=0):
    return Document(
        page_content=text,
        metadata={"filename": filename, "page": page,
                  "chunk_id": f"{filename}#p{page}-{idx}", "chunk_index": idx},
    )


@pytest.fixture(scope="module")
def retriever(tmp_path_factory):
    settings = Settings()
    store = DocumentStore(
        settings, persist_dir=tmp_path_factory.mktemp("chroma"))
    store.add_documents([
        make_doc("Employees receive 20 days of paid annual leave per year. "
                 "Unused leave carry-over is limited.", "leave_policy.pdf"),
        make_doc("The daily meal allowance during business travel is $75. "
                 "Receipts are required over $25.", "expense_policy.pdf"),
        make_doc("Passwords must be at least 14 characters. MFA is required "
                 "for email and VPN access.", "it_security_policy.pdf"),
    ])
    return HybridRetriever(store)


def test_tokenize():
    assert tokenize("Annual-Leave, Policy 4.2!") == ["annual", "leave", "policy", "4", "2"]


def test_keyword_search_finds_exact_terms(retriever):
    hits = retriever.keyword_search("meal allowance receipts", top_k=3)
    assert hits and hits[0]["metadata"]["filename"] == "expense_policy.pdf"
    assert hits[0]["keyword_score"] > 0


def test_hybrid_search_merges_and_ranks(retriever):
    results = retriever.search("How many vacation days do employees get?", top_k=3)
    assert results
    assert results[0]["metadata"]["filename"] == "leave_policy.pdf"
    assert results[0]["rank"] == 1
    assert results[0]["rrf_score"] > 0
    assert "injection_flags" in results[0]


def test_hybrid_search_scores_present(retriever):
    results = retriever.search("password MFA VPN", top_k=3)
    top = results[0]
    assert top["metadata"]["filename"] == "it_security_policy.pdf"
    assert top["semantic_score"] is not None or top["keyword_score"] is not None
