"""Streamlit UI for the Enterprise Agentic RAG Assistant.

Run: streamlit run app.py
Author: Sindhuja Lakkapally
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from rag.agent import RAGAgent
from rag.config import PROJECT_ROOT, Settings
from rag.ingest import load_directory, load_document
from rag.llm import LLMClient
from rag.retrieval import HybridRetriever
from rag.store import DocumentStore

st.set_page_config(page_title="Enterprise Agentic RAG Assistant", layout="wide")


@st.cache_resource
def get_store() -> DocumentStore:
    return DocumentStore(Settings())


@st.cache_resource
def get_agent(_store: DocumentStore) -> RAGAgent:
    settings = Settings()
    return RAGAgent(HybridRetriever(_store), LLMClient(settings), settings)


settings = Settings()
store = get_store()

st.title("Enterprise Agentic RAG Assistant")
st.caption(
    "Ask questions about company documents. Answers are grounded in the "
    "indexed documents with source citations — or the assistant says when "
    "it does not have enough information."
)

with st.sidebar:
    st.header("Documents")
    st.write(f"**Indexed chunks:** {store.count()}")
    for name in store.filenames():
        st.write(f"- {name}")

    uploaded = st.file_uploader(
        "Upload PDF, .txt or .md files",
        type=["pdf", "txt", "md"],
        accept_multiple_files=True,
    )
    if uploaded and st.button("Index uploaded files"):
        total = 0
        for file in uploaded:
            with tempfile.NamedTemporaryFile(
                suffix=Path(file.name).suffix, delete=False
            ) as tmp:
                tmp.write(file.getbuffer())
                tmp_path = Path(tmp.name)
            # Preserve the original filename for citations.
            named_path = tmp_path.with_name(file.name)
            tmp_path.rename(named_path)
            docs = load_document(
                named_path, settings.chunk_size, settings.chunk_overlap
            )
            total += store.add_documents(docs)
            named_path.unlink(missing_ok=True)
        get_agent.clear()
        st.success(f"Indexed {total} new chunks.")
        st.rerun()

    if st.button("Load sample company policies"):
        docs = load_directory(
            PROJECT_ROOT / "sample_data",
            settings.chunk_size,
            settings.chunk_overlap,
        )
        added = store.add_documents(docs)
        get_agent.clear()
        st.success(f"Indexed {added} new chunks from sample_data/.")
        st.rerun()

    st.divider()
    if settings.llm_provider != "mock" and not settings.api_key:
        st.warning(
            "No LLM API key is configured on this deployment yet, so "
            "live answers are disabled. Documents can still be indexed. "
            "Set GEMINI_API_KEY in the hosting dashboard to enable answers."
        )
    st.write(f"**LLM provider:** {settings.llm_provider} / {settings.resolved_model}")
    st.write(f"**Embeddings:** {settings.embedding_provider}")
    st.write(f"**Max query retries:** {settings.max_retries}")

if "history" not in st.session_state:
    st.session_state.history = []

for item in st.session_state.history:
    with st.chat_message("user"):
        st.write(item["question"])
    with st.chat_message("assistant"):
        st.write(item["answer"])

question = st.chat_input("Ask about company policy, e.g. How many annual leave days do I get?")
if question:
    if store.count() == 0:
        st.warning("No documents indexed yet. Upload files or load the sample policies first.")
    else:
        with st.chat_message("user"):
            st.write(question)
        try:
            with st.spinner("Searching documents and checking evidence..."):
                result = get_agent(store).ask(question)
        except RuntimeError as exc:
            st.error(
                "Live answers are not available right now. "
                f"({exc})"
            )
            st.stop()
        st.session_state.history.append(result)
        with st.chat_message("assistant"):
            st.write(result["answer"])
            st.caption(
                f"{result['provider']}/{result['model']} · "
                f"{result['latency_seconds']}s · retries: {result['retries']}"
            )
            flagged = [c for c in result["chunks"] if c["injection_flags"]]
            if flagged:
                st.warning(
                    "Suspicious instruction-like text was detected in "
                    f"{len(flagged)} retrieved chunk(s) and ignored "
                    f"({', '.join(sorted({f for c in flagged for f in c['injection_flags']}))})."
                )
            with st.expander("Sources used"):
                for chunk in result["chunks"]:
                    meta = chunk["metadata"]
                    st.markdown(
                        f"**#{chunk['rank']} [{meta['filename']}, p.{meta['page']}]** "
                        f"· semantic: {chunk['semantic_score']} "
                        f"· keyword: {chunk['keyword_score']} "
                        f"· fused RRF: {chunk['rrf_score']}"
                    )
                    st.write(chunk["text"])
                    st.divider()
            with st.expander("Agent trace"):
                st.json(result["trace"])
