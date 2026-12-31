"""Suggested questions generated from the user's indexed documents.

Deterministic template generation from document titles and section
headings found in chunk text, so suggestions change when documents
change and never cost an LLM call. Before any upload, general starter
questions about how the assistant works are shown instead.
"""
from __future__ import annotations

import re

STARTERS = [
    ("👋 Say hello", "Hello!"),
    ("📄 What can you do?", "What can you help me with?"),
    ("📚 How do I add documents?", "How do I add my documents?"),
]

# Topic keywords -> a natural question about that topic.
TOPIC_QUESTIONS = [
    ("annual leave", "How many annual leave days do I get?"),
    ("sick leave", "How does sick leave work?"),
    ("parental", "What parental leave is available?"),
    ("remote work", "What are the remote work rules?"),
    ("hybrid", "How many days per week do hybrid employees work from the office?"),
    ("expense", "Within how many days must expenses be submitted?"),
    ("hotel", "What is the hotel expense limit?"),
    ("mileage", "How is mileage reimbursed?"),
    ("health insurance", "What percentage of health insurance premium does the company pay?"),
    ("401", "How does the retirement plan matching work?"),
    ("tuition", "Is there tuition reimbursement?"),
    ("password", "What are the password requirements?"),
    ("phishing", "What should I do about a phishing email?"),
    ("onboarding", "What happens during my first week of onboarding?"),
    ("probation", "How long is the probation period?"),
    ("wellness", "What wellness benefits are offered?"),
    ("stipend", "Is there a remote-work stipend?"),
    ("vpn", "When must I use the VPN?"),
    ("notice period", "What notice period is required when resigning?"),
]


def suggest_questions(chunks: list[dict], limit: int = 4) -> list[tuple[str, str]]:
    """Return [(label, question)] derived from indexed chunk content."""
    if not chunks:
        return STARTERS[:limit]
    text = " ".join(c["text"].lower() for c in chunks)
    suggestions: list[tuple[str, str]] = []
    seen_files: list[str] = []
    for chunk in chunks:
        name = chunk["metadata"]["filename"]
        if name not in seen_files:
            seen_files.append(name)
    for keyword, question in TOPIC_QUESTIONS:
        if keyword in text and question not in [q for _, q in suggestions]:
            label = keyword.title()
            suggestions.append((f"💬 {label}", question))
        if len(suggestions) >= limit:
            return suggestions
    # Fall back to per-document questions so new/unknown documents still
    # produce relevant suggestions.
    for name in seen_files:
        if len(suggestions) >= limit:
            break
        title = re.sub(r"[_-]+", " ", name.rsplit(".", 1)[0]).strip().title()
        question = f"What does the {title} document say?"
        if question not in [q for _, q in suggestions]:
            suggestions.append((f"📄 {title}", question))
    return suggestions[:limit]
