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


def readable_name(filename: str) -> str:
    """'leave_policy.pdf' -> 'Leave Policy' for display."""
    stem = re.sub(r"\.[A-Za-z0-9]+$", "", filename or "")
    words = [w for w in re.split(r"[_\-\s]+", stem) if w]
    special = {"it": "IT", "hr": "HR", "vpn": "VPN", "hsa": "HSA"}
    return " ".join(special.get(w.lower(), w.capitalize()) for w in words) or filename


def short_source_label(metadata: dict) -> str:
    """Short source reference shown below an answer, e.g. 'Leave Policy · Page 1'."""
    return f"{readable_name(metadata['filename'])} · Page {metadata['page']}"


def strip_inline_citations(answer: str) -> str:
    """Remove [file.pdf, p.N] markers for display; sources render separately."""
    text = CITATION_RE.sub("", answer or "")
    text = re.sub(r"[ \t]+([.,;:])", r"\1", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def answer_heading(citations: list[dict], question: str = "") -> str:
    """Short heading for a clean answer card, from the cited document."""
    if citations:
        return readable_name(citations[0]["metadata"]["filename"])
    return ""


def supporting_paragraph(chunk_text: str, max_chars: int = 420) -> str:
    """Only the relevant supporting text, cleaned of sample headers."""
    text = " ".join((chunk_text or "").split())
    text = re.sub(r"^[^.]{0,80}\(SAMPLE DOCUMENT\)[^.]*\.\s*", "", text)
    text = re.sub(r"^Version [^.]*\.\s*", "", text)
    text = re.sub(r"^Owner: [^.]*\.\s*", "", text)
    text = re.sub(r"^\d+\.\s+[A-Z][A-Za-z ]{2,40}\s+(?=[A-Z])", "", text)
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[:end + 1] if end > 120 else cut.rstrip() + "…")
