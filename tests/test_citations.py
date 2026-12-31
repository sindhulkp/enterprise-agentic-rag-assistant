from rag.citations import extract_citations, format_citation, verify_citations

CHUNKS = [
    {"text": "x", "metadata": {"filename": "leave_policy.pdf", "page": 1,
                               "chunk_id": "a"}},
    {"text": "y", "metadata": {"filename": "expense_policy.pdf", "page": 2,
                               "chunk_id": "b"}},
]


def test_format_citation():
    assert format_citation(CHUNKS[0]["metadata"]) == "[leave_policy.pdf, p.1]"


def test_extract_citations():
    answer = "20 days [leave_policy.pdf, p.1]. Meals $75 [expense_policy.pdf, p.2]."
    assert extract_citations(answer) == [
        ("leave_policy.pdf", 1), ("expense_policy.pdf", 2)]


def test_verify_citations_valid_and_invalid():
    good = verify_citations("20 days [leave_policy.pdf, p.1].", CHUNKS)
    assert good["all_valid"] is True
    bad = verify_citations("Made up [unknown.pdf, p.9].", CHUNKS)
    assert bad["all_valid"] is False
    assert bad["invalid"] == [("unknown.pdf", 9)]
    none = verify_citations("No citations here.", CHUNKS)
    assert none["all_valid"] is False

from rag.citations import split_sources

def test_split_sources_only_cited_in_answer_citations():
    chunks = [
        {"text": "a", "metadata": {"filename": "leave_policy.pdf", "page": 1, "chunk_id": "1"}},
        {"text": "b", "metadata": {"filename": "expense_policy.pdf", "page": 2, "chunk_id": "2"}},
    ]
    split = split_sources("20 days [leave_policy.pdf, p.1].", chunks)
    assert [c["metadata"]["filename"] for c in split["answer_citations"]] == ["leave_policy.pdf"]
    assert len(split["retrieved"]) == 2
