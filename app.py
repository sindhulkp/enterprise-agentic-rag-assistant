"""Streamlit UI for the Enterprise Agentic RAG Assistant.

Run: streamlit run app.py
Author: Sindhuja Lakkapally
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
import uuid
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from rag.agent import RAGAgent
from rag.config import PROJECT_ROOT, Settings
from rag.ingest import load_directory, load_document
from rag.llm import LLMClient
from rag.pageview import pdf_page_text, render_pdf_page
from rag.retrieval import HybridRetriever
from rag.security import redact_for_display
from rag.store import DocumentStore

st.set_page_config(page_title="Enterprise AI Assistant", layout="wide",
                   initial_sidebar_state="expanded")

CSS = """
<style>
.block-container {padding-top: 1.2rem; max-width: 1100px;}
.hero {background: linear-gradient(135deg,#0f2233,#12314a); border:1px solid #1e3a52;
 border-radius:16px; padding:18px 22px; margin-bottom:14px;}
.hero h1 {font-size:1.55rem; margin:0;}
.hero p {color:#9fb6cc; margin:4px 0 0;}
.badge {float:right; background:#14532d; color:#4ade80; padding:3px 12px;
 border-radius:999px; font-size:.8rem; font-weight:600;}
.stat {background:#111c30; border:1px solid #1e3a52; border-radius:14px;
 padding:14px 18px;}
.stat .num {font-size:1.7rem; font-weight:700;}
.stat .lbl {color:#9fb6cc; font-size:.85rem;}
.ready {color:#4ade80;} .empty {color:#fbbf24;}
.step {border-left:3px solid #38bdf8; padding:4px 0 4px 12px; margin:6px 0;}
.step small {color:#9fb6cc;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

settings = Settings()

# --- per-session isolation: each browser session gets its own collection ---
if "session_id" not in st.session_state:
    st.session_state.session_id = uuid.uuid4().hex[:12]
    st.session_state.history = []
    st.session_state.doc_bytes = {}       # filename -> bytes (for page view)
    st.session_state.security_log = []
    st.session_state.query_times = []
    st.session_state.pending_question = None


@st.cache_resource
def get_store(session_id: str) -> DocumentStore:
    return DocumentStore(
        settings,
        persist_dir=PROJECT_ROOT / "chroma_db" / "sessions" / session_id,
        collection_name=f"session_{session_id}",
    )


store = get_store(st.session_state.session_id)


def get_agent() -> RAGAgent:
    return RAGAgent(HybridRetriever(store), LLMClient(settings), settings)


def rate_limited() -> bool:
    now = time.time()
    st.session_state.query_times = [
        t for t in st.session_state.query_times if now - t < 60]
    return len(st.session_state.query_times) >= settings.max_queries_per_minute


# --- sidebar: documents ----------------------------------------------------
with st.sidebar:
    st.markdown("### Enterprise AI Assistant")
    if st.button("＋ New chat", use_container_width=True):
        st.session_state.history = []
        st.rerun()
    st.divider()
    st.markdown("#### Documents")
    counts = store.document_counts()
    if counts:
        for name, n in counts.items():
            col1, col2 = st.columns([5, 1])
            col1.write(f"📄 {name} · {n} chunk{'s' if n != 1 else ''}")
            if col2.button("✕", key=f"del-{name}", help=f"Remove {name}"):
                store.delete_document(name)
                st.session_state.doc_bytes.pop(name, None)
                st.rerun()
        if st.button("Clear index", use_container_width=True):
            store.reset()
            st.session_state.doc_bytes = {}
            st.rerun()
    else:
        st.caption("No documents indexed in this session yet.")

    uploaded = st.file_uploader(
        f"Upload files (PDF/txt/md, max {settings.max_upload_files} files, "
        f"{settings.max_upload_mb} MB each)",
        type=["pdf", "txt", "md"], accept_multiple_files=True)
    if uploaded and st.button("Index uploaded files", use_container_width=True):
        if len(uploaded) > settings.max_upload_files:
            st.error(f"Too many files: max {settings.max_upload_files} at once.")
        else:
            total = 0
            for file in uploaded:
                data = file.getvalue()
                if len(data) > settings.max_upload_mb * 1024 * 1024:
                    st.error(f"{file.name} exceeds {settings.max_upload_mb} MB; skipped.")
                    continue
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / file.name
                    path.write_bytes(data)
                    docs = load_document(path, settings.chunk_size,
                                         settings.chunk_overlap)
                total += store.add_documents(docs)
                st.session_state.doc_bytes[file.name] = data
            st.success(f"Indexed {total} new chunks.")
            st.rerun()

    if st.button("Load sample company policies", use_container_width=True):
        docs = load_directory(PROJECT_ROOT / "sample_data",
                              settings.chunk_size, settings.chunk_overlap)
        added = store.add_documents(docs)
        for pdf in (PROJECT_ROOT / "sample_data").glob("*.pdf"):
            st.session_state.doc_bytes[pdf.name] = pdf.read_bytes()
        st.success(f"Indexed {added} new chunks from sample policies.")
        st.rerun()

    st.divider()
    if settings.llm_provider != "mock" and not settings.api_key:
        st.warning("No LLM API key is configured on this deployment yet, so "
                   "live answers are disabled. Documents can still be indexed.")
    st.caption(f"LLM: {settings.llm_provider} / {settings.resolved_model} · "
               f"Embeddings: {settings.embedding_provider} · "
               f"Max retries: {settings.max_retries}")

# --- header + stats ----------------------------------------------------------
counts = store.document_counts()
ready = store.count() > 0
st.markdown(
    f"""<div class="hero"><span class="badge">● Online</span>
    <h1>🤖 Enterprise AI Assistant</h1>
    <p>Intelligent company knowledge platform — answers grounded in indexed
    documents with source citations, or an honest "not enough information".</p>
    </div>""", unsafe_allow_html=True)
c1, c2, c3 = st.columns(3)
c1.markdown(f'<div class="stat"><div class="num">{len(counts)}</div>'
            f'<div class="lbl">Documents</div></div>', unsafe_allow_html=True)
c2.markdown(f'<div class="stat"><div class="num">{store.count()}</div>'
            f'<div class="lbl">Chunks</div></div>', unsafe_allow_html=True)
c3.markdown(f'<div class="stat"><div class="num {"ready" if ready else "empty"}">'
            f'{"Ready" if ready else "Empty"}</div>'
            f'<div class="lbl">Index status</div></div>', unsafe_allow_html=True)
st.write("")

tab_chat, tab_eval, tab_security = st.tabs(
    ["💬 Assistant", "📊 Evaluation dashboard", "🛡️ Security log"])


def show_page(filename: str, page: int, key: str) -> None:
    if st.button(f"View {filename} p.{page}", key=key):
        data = st.session_state.doc_bytes.get(filename)
        sample = PROJECT_ROOT / "sample_data" / filename
        source = data if data else (sample if sample.exists() else None)
        if source is None:
            st.info("Original file not available in this session; "
                    "showing extracted chunk text above.")
            return
        try:
            if filename.lower().endswith(".pdf"):
                st.image(render_pdf_page(source, page),
                         caption=f"{filename} — page {page}")
            else:
                st.code(pdf_page_text(source, page)[:4000])
        except Exception as exc:
            st.error(f"Could not render page: {exc}")


def render_result(item: dict, idx: int) -> None:
    st.write(item["answer"])
    st.caption(f"intent: {item.get('intent', 'document')} · "
               f"{item['provider']}/{item['model']} · "
               f"{item['latency_seconds']}s · retries: {item['retries']}")
    if item.get("security_events"):
        st.warning("Suspicious instruction-like text in retrieved sources was "
                   "quarantined and ignored. See the Security log tab.")
    cited = item.get("answer_citations", [])
    if cited:
        with st.expander("✅ Answer citations (sources supporting this answer)"):
            seen = set()
            for chunk in cited:
                meta = chunk["metadata"]
                key = (meta["filename"], meta["page"])
                st.markdown(f"**[{meta['filename']}, p.{meta['page']}]**")
                st.write(redact_for_display(chunk["text"]))
                if key not in seen:
                    show_page(meta["filename"], int(meta["page"]),
                              f"page-{idx}-{meta['chunk_id']}")
                    seen.add(key)
    if item.get("chunks"):
        with st.expander("🔎 Retrieved documents (all search results + scores)"):
            for chunk in item["chunks"]:
                meta = chunk["metadata"]
                flag = " ⚠️ quarantined" if chunk.get("injection_flags") else ""
                st.markdown(
                    f"**#{chunk['rank']} [{meta['filename']}, p.{meta['page']}]**{flag} "
                    f"· semantic: {chunk['semantic_score']} "
                    f"· keyword: {chunk['keyword_score']} "
                    f"· fused RRF: {chunk['rrf_score']}")
                st.write(redact_for_display(chunk["text"]))
                st.divider()
    if item.get("trace"):
        with st.expander("🧭 Agent workflow"):
            labels = {"intent": "Understand intent", "retrieve": "Search documents",
                      "evaluate_evidence": "Check evidence",
                      "rewrite_query": "Rewrite query & retry",
                      "generate_answer": "Answer with citations",
                      "insufficient_evidence": "Not enough information"}
            for step in item["trace"]:
                detail = ""
                if step["step"] == "intent":
                    detail = f" — {step.get('intent')} ({step.get('reason', '')})"
                elif step["step"] == "evaluate_evidence":
                    detail = (f" — {'sufficient' if step.get('sufficient') else 'insufficient'}"
                              f" via {step.get('method', '')}")
                elif step["step"] == "retrieve":
                    detail = f" — {len(step.get('results', []))} results"
                st.markdown(
                    f'<div class="step"><b>{labels.get(step["step"], step["step"])}</b>'
                    f'{detail} <small>{step.get("duration_ms", 0)} ms</small></div>',
                    unsafe_allow_html=True)
            with st.expander("Advanced: raw trace (JSON)"):
                st.json(item["trace"])


with tab_chat:
    if not st.session_state.history:
        st.markdown("### How can I help you today?")
        suggestions = [
            ("🌴 Leave policy", "How many annual leave days do I get?"),
            ("🏠 Remote work", "How many days per week do hybrid employees work from the office?"),
            ("🎁 Employee benefits", "What percentage of health insurance premium does the company pay?"),
            ("🧾 Expense policy", "Within how many days must expenses be submitted?"),
        ]
        cols = st.columns(2)
        for i, (label, question) in enumerate(suggestions):
            if cols[i % 2].button(label, use_container_width=True, key=f"sug-{i}"):
                st.session_state.pending_question = question
                st.rerun()
    for idx, item in enumerate(st.session_state.history):
        with st.chat_message("user"):
            st.write(item["question"])
        with st.chat_message("assistant"):
            render_result(item, idx)

    question = st.chat_input("Ask about your documents…")
    if st.session_state.pending_question:
        question = st.session_state.pending_question
        st.session_state.pending_question = None
    if question:
        if rate_limited():
            st.error(f"Rate limit: max {settings.max_queries_per_minute} "
                     "questions per minute. Please wait a moment.")
        else:
            st.session_state.query_times.append(time.time())
            with st.chat_message("user"):
                st.write(question)
            try:
                with st.spinner("Checking intent, searching documents, verifying evidence…"):
                    result = get_agent().ask(question)
            except RuntimeError as exc:
                st.error(f"Live answers are not available right now. ({exc})")
                st.stop()
            st.session_state.history.append(result)
            st.session_state.security_log.extend(result.get("security_events", []))
            with st.chat_message("assistant"):
                render_result(result, len(st.session_state.history) - 1)

with tab_eval:
    st.markdown("### Evaluation dashboard")
    results_path = PROJECT_ROOT / "eval" / "results.json"
    questions_path = PROJECT_ROOT / "eval" / "questions.json"
    if results_path.exists():
        report = json.loads(results_path.read_text())
        m = report["metrics"]
        st.caption(f"Measured {report['date']} · {report['provider']} / "
                   f"{report['model']} · embeddings: {report['embedding_provider']}")
        cols = st.columns(4)
        cols[0].metric("Retrieval accuracy", f"{m['retrieval_accuracy_pct']}%")
        cols[1].metric("Answer correctness", f"{m['answer_correctness_pct']}%")
        cols[2].metric("Citation quality", f"{m['citation_quality_pct']}%")
        cols[3].metric("Latency mean", f"{m['latency_mean_s']}s",
                       help=f"median {m['latency_median_s']}s · p95 {m['latency_p95_s']}s")
        if "by_category" in report:
            st.markdown("#### By category")
            st.dataframe([{"category": k, **v}
                          for k, v in report["by_category"].items()],
                         use_container_width=True)
        st.markdown("#### Per-question results")
        st.dataframe(
            [{"id": r["id"], "type": r["type"], "correct": r["correctness_ok"],
              "citation": r["citation_ok"], "retries": r["retries"],
              "latency_s": r["latency_seconds"]} for r in report["rows"]],
            use_container_width=True)
        st.caption(report.get("method", ""))
    if questions_path.exists():
        dataset = json.loads(questions_path.read_text())
        st.markdown(f"#### Test dataset ({len(dataset)} questions)")
        st.dataframe(dataset, use_container_width=True)
    st.info("Re-run locally: `python eval/run_eval.py` "
            "(writes eval/results.json + eval/RESULTS.md).")

with tab_security:
    st.markdown("### Security log (this session)")
    st.caption("Metadata only — suspicious instruction text itself is never "
               "displayed here or in answers.")
    if st.session_state.security_log:
        st.dataframe(st.session_state.security_log, use_container_width=True)
    else:
        st.success("No quarantined content in this session yet.")
