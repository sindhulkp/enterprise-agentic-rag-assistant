"""Render docs/architecture.png with matplotlib (no graphviz needed)."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

BOXES = [
    # (x, y, w, h, label, colour)
    (0.02, 0.78, 0.20, 0.16, "Documents\nPDF / txt / md\nupload", "#dbeafe"),
    (0.28, 0.78, 0.20, 0.16, "Ingestion\nPyMuPDF extract\nchunk + metadata\n(file, page, id)", "#dbeafe"),
    (0.54, 0.78, 0.20, 0.16, "Embeddings\nall-MiniLM-L6-v2\n(local) or OpenAI", "#dbeafe"),
    (0.80, 0.78, 0.18, 0.16, "ChromaDB\npersistent\nvector store", "#bfdbfe"),
    (0.02, 0.42, 0.20, 0.16, "Employee question\n(Streamlit UI)\nintent routing first", "#dcfce7"),
    (0.28, 0.42, 0.20, 0.16, "Hybrid retrieval\nsemantic + BM25\nRRF merge/rank", "#fef9c3"),
    (0.54, 0.42, 0.20, 0.16, "Evidence check\nscore thresholds +\nLLM judge if borderline", "#fef9c3"),
    (0.80, 0.55, 0.18, 0.14, "Answer with\ncitations\n[file, p.N]", "#dcfce7"),
    (0.80, 0.34, 0.18, 0.14, "Rewrite query\nretry (max 2)", "#fee2e2"),
    (0.54, 0.10, 0.20, 0.14, "Insufficient\nevidence reply", "#fee2e2"),
    (0.02, 0.10, 0.42, 0.14,
     "Security: untrusted data, injection quarantine + redaction,\nrate/upload limits, per-session isolation, security log",
     "#f3e8ff"),
]

ARROWS = [
    (0.22, 0.86, 0.28, 0.86), (0.48, 0.86, 0.54, 0.86), (0.74, 0.86, 0.80, 0.86),
    (0.22, 0.50, 0.28, 0.50), (0.48, 0.50, 0.54, 0.50),
    (0.74, 0.54, 0.80, 0.60), (0.74, 0.46, 0.80, 0.42),
    (0.89, 0.34, 0.40, 0.40), (0.64, 0.42, 0.64, 0.24),
    (0.89, 0.78, 0.40, 0.58),
]


def main() -> None:
    fig, ax = plt.subplots(figsize=(13, 7.5))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("Enterprise Agentic RAG Assistant — Architecture",
                 fontsize=15, fontweight="bold", pad=14)
    for x, y, w, h, label, colour in BOXES:
        ax.add_patch(FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.008,rounding_size=0.015",
            facecolor=colour, edgecolor="#334155", linewidth=1.2))
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center",
                fontsize=9.5)
    for x1, y1, x2, y2 in ARROWS:
        ax.add_patch(FancyArrowPatch(
            (x1, y1), (x2, y2), arrowstyle="->", mutation_scale=14,
            color="#334155", linewidth=1.4,
            connectionstyle="arc3,rad=0.08"))
    ax.text(0.765, 0.575, "yes", fontsize=9, style="italic")
    ax.text(0.765, 0.435, "no", fontsize=9, style="italic")
    ax.text(0.655, 0.32, "retries\nexhausted", fontsize=8, style="italic")
    out = Path(__file__).parent / "architecture.png"
    fig.tight_layout()
    fig.savefig(out, dpi=180)
    print(f"wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
