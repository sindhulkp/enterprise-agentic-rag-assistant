"""Citation formatting and verification."""
from __future__ import annotations

import re

CITATION_RE = re.compile(r"\[([^\[\],]+),\s*p\.\s*(\d+)\]")


def format_citation(metadata: dict) -> str:
    return f"[{metadata['filename']}, p.{metadata['page']}]"


def extract_citations(answer: str) -> list[tuple[str, int]]:
    """Return [(filename, page), ...] cited in an answer."""
    return [(name.strip(), int(page)) for name, page in CITATION_RE.findall(answer)]


def verify_citations(answer: str, chunks: list[dict]) -> dict:
    """Check that every citation points at a chunk that was retrieved."""
    valid = {(c["metadata"]["filename"], int(c["metadata"]["page"])) for c in chunks}
    cited = extract_citations(answer)
    invalid = [c for c in cited if c not in valid]
    return {
        "cited": cited,
        "invalid": invalid,
        "all_valid": bool(cited) and not invalid,
    }


def split_sources(answer: str, chunks: list[dict]) -> dict:
    """Separate chunks actually cited in the answer from all retrieved.

    Returns {"answer_citations": [...], "retrieved": [...]} where the first
    list contains only retrieved chunks whose (filename, page) is cited.
    """
    cited = set(extract_citations(answer))
    answer_citations = [
        c for c in chunks
        if (c["metadata"]["filename"], int(c["metadata"]["page"])) in cited
    ]
    return {"answer_citations": answer_citations, "retrieved": list(chunks)}
