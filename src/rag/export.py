"""Download a response or a whole conversation as a PDF with citations."""
from __future__ import annotations

import io
from datetime import date


def _escape(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def conversation_pdf(title: str, messages: list[dict]) -> bytes:
    """Render [{question, answer, answer_citations}] to PDF bytes."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                            leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=title, author="Enterprise AI Assistant")
    styles = getSampleStyleSheet()
    story = [Paragraph(_escape(title), styles["Title"]),
             Paragraph(f"Exported {date.today().isoformat()} · "
                       "Enterprise AI Assistant", styles["Normal"]),
             Spacer(1, 6 * mm)]
    for item in messages:
        story.append(Paragraph(
            f"<b>You:</b> {_escape(item['question'])}", styles["Heading3"]))
        story.append(Paragraph(
            f"<b>Assistant:</b> {_escape(item['answer'])}", styles["Normal"]))
        citations = item.get("answer_citations") or []
        seen = []
        for chunk in citations:
            meta = chunk.get("metadata", {})
            label = f"{meta.get('filename', '?')}, p.{meta.get('page', '?')}"
            if label not in seen:
                seen.append(label)
        if seen:
            story.append(Paragraph(
                "<b>Sources:</b> " + "; ".join(_escape(s) for s in seen),
                styles["Normal"]))
        story.append(Spacer(1, 4 * mm))
    doc.build(story)
    return buffer.getvalue()
