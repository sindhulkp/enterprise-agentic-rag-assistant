"""Streamlit UI for the Enterprise AI Assistant.

Clean user dashboard (chat, documents, history) with a separate
admin-only dashboard for evaluation, security log and system settings.
Per-user accounts: documents, index and chat history are private to
the logged-in user.

Run: streamlit run app.py
Author: Sindhuja Lakkapally
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

sys.path.insert(0, str(Path(__file__).parent / "src"))

from rag.accounts import DEMO_PASSWORD, DEMO_USERNAME, AccountStore
from rag.agent import RAGAgent
from rag.config import PROJECT_ROOT, Settings
from rag.export import conversation_pdf
from rag.ingest import load_directory, load_document
from rag.llm import LLMClient
from rag.pageview import pdf_page_text, render_pdf_page
from rag.retrieval import HybridRetriever
from rag.security import redact_for_display
from rag.store import DocumentStore
from rag.suggestions import suggest_questions

st.set_page_config(page_title="Enterprise AI Assistant", layout="wide",
                   initial_sidebar_state="expanded")

settings = Settings()
accounts = AccountStore()
DATA_DIR = PROJECT_ROOT / "data" / "users"

THEMES = {
    "dark": dict(bg="#0b1220", panel="#111c30", border="#1e3a52",
                 text="#e5edf7", muted="#9fb6cc", hero1="#0f2233",
                 hero2="#12314a", accent="#38bdf8"),
    "light": dict(bg="#f6f8fb", panel="#ffffff", border="#d7e0ea",
                  text="#14202e", muted="#5b6b7c", hero1="#e8f1fa",
                  hero2="#dbeafe", accent="#0369a1"),
}


def apply_theme(theme: str) -> None:
    t = THEMES.get(theme, THEMES["dark"])
    st.markdown(f"""
<style>
.stApp {{background:{t['bg']}; color:{t['text']};}}
.block-container {{padding-top:1.1rem; max-width:1100px;}}
.hero {{background:linear-gradient(135deg,{t['hero1']},{t['hero2']});
 border:1px solid {t['border']}; border-radius:16px;
 padding:18px 22px; margin-bottom:14px;}}
.hero h1 {{font-size:1.55rem; margin:0; color:{t['text']};}}
.hero p {{color:{t['muted']}; margin:4px 0 0;}}
.badge {{float:right; background:#14532d; color:#4ade80; padding:3px 12px;
 border-radius:999px; font-size:.8rem; font-weight:600;}}
.stat {{background:{t['panel']}; border:1px solid {t['border']};
 border-radius:14px; padding:14px 18px;}}
.stat .num {{font-size:1.5rem; font-weight:700; color:{t['text']};}}
.stat .lbl {{color:{t['muted']}; font-size:.85rem;}}
.ready {{color:#22c55e;}} .empty {{color:#f59e0b;}}
.step {{border-left:3px solid {t['accent']}; padding:4px 0 4px 12px; margin:6px 0;}}
.step small {{color:{t['muted']};}}
button {{min-height:44px;}}
@media (max-width: 700px) {{
  .block-container {{padding-left:.6rem; padding-right:.6rem;}}
  .hero h1 {{font-size:1.2rem;}}
  .stat .num {{font-size:1.15rem;}}
}}
</style>""", unsafe_allow_html=True)


# --- session state -----------------------------------------------------------
for key, default in [("user", None), ("conversation_id", None),
                     ("pending_question", None), ("query_times", []),
                     ("view", "assistant"), ("theme", "dark")]:
    st.session_state.setdefault(key, default)


@st.cache_resource
def get_store(user_id: int) -> DocumentStore:
    """Each user's private index (own Chroma collection + directory)."""
    return DocumentStore(
        settings,
        persist_dir=DATA_DIR / str(user_id) / "chroma",
        collection_name=f"user_{user_id}",
    )


def user_files_dir(user_id: int) -> Path:
    path = DATA_DIR / str(user_id) / "files"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_agent(user_id: int) -> RAGAgent:
    return RAGAgent(HybridRetriever(get_store(user_id)),
                    LLMClient(settings), settings)


def rate_limited() -> bool:
    now = time.time()
    st.session_state.query_times = [
        t for t in st.session_state.query_times if now - t < 60]
    return len(st.session_state.query_times) >= settings.max_queries_per_minute


# --- login -------------------------------------------------------------------
def login_screen() -> None:
    apply_theme(st.session_state.theme)
    st.markdown(
        """<div class="hero"><span class="badge">● Online</span>
        <h1>🤖 Enterprise AI Assistant</h1>
        <p>Ask questions about your company documents and get answers
        with citations to the exact source page.</p></div>""",
        unsafe_allow_html=True)
    tab_login, tab_signup = st.tabs(["Log in", "Create account"])
    with tab_login:
        username = st.text_input("Username", key="login-user")
        password = st.text_input("Password", type="password", key="login-pw")
        if st.button("Log in", use_container_width=True):
            user = accounts.authenticate(username, password)
            if user:
                st.session_state.user = user
                st.session_state.theme = user.get("theme", "dark")
                st.rerun()
            st.error("Incorrect username or password. Please try again.")
        st.divider()
        st.caption("Just looking? Try the demo account with sample "
                   "company policies — no sign-up needed.")
        if st.button("▶ Try the demo", use_container_width=True):
            user = accounts.authenticate(DEMO_USERNAME, DEMO_PASSWORD)
            st.session_state.user = user
            st.rerun()
    with tab_signup:
        new_user = st.text_input("Choose a username", key="signup-user")
        new_pw = st.text_input("Choose a password (6+ characters)",
                               type="password", key="signup-pw")
        if st.button("Create my account", use_container_width=True):
            try:
                accounts.create_user(new_user, new_pw)
                st.success("Account created. You can log in now.")
            except ValueError as exc:
                st.error(str(exc))


if not st.session_state.user:
    login_screen()
    st.stop()

user = st.session_state.user
user_id = user["id"]
is_admin = user["role"] == "admin"
store = get_store(user_id)
apply_theme(st.session_state.theme)

if st.session_state.conversation_id is None:
    existing = accounts.list_conversations(user_id)
    st.session_state.conversation_id = (
        existing[0]["id"] if existing
        else accounts.create_conversation(user_id))


def current_messages() -> list[dict]:
    return accounts.list_messages(user_id, st.session_state.conversation_id)


def ask_question(question: str) -> None:
    if rate_limited():
        st.error("You're asking questions very quickly. "
                 "Please wait a moment and try again.")
        return
    st.session_state.query_times.append(time.time())
    history = [{"question": m["question"], "answer": m["answer"]}
               for m in current_messages()]
    try:
        with st.spinner("Reading your documents and checking the evidence…"):
            result = get_agent(user_id).ask(question, history=history)
    except RuntimeError:
        st.error("Live answers are not available right now. "
                 "Please try again in a little while.")
        return
    accounts.add_message(user_id, st.session_state.conversation_id, result)
    if result.get("security_events"):
        accounts.record_security_events(user_id, result["security_events"])


# --- sidebar -----------------------------------------------------------------
with st.sidebar:
    st.markdown("### Enterprise AI Assistant")
    st.caption(f"Signed in as **{user['username']}**"
               + (" (administrator)" if is_admin else ""))
    theme_label = st.radio("Appearance", ["Dark", "Light"], horizontal=True,
                           index=0 if st.session_state.theme == "dark" else 1)
    chosen_theme = theme_label.lower()
    if chosen_theme != st.session_state.theme:
        st.session_state.theme = chosen_theme
        accounts.set_theme(user_id, chosen_theme)
        st.rerun()
    if st.button("Log out", use_container_width=True):
        st.session_state.user = None
        st.session_state.conversation_id = None
        st.rerun()
    st.divider()

    if st.button("＋ New chat", use_container_width=True):
        st.session_state.conversation_id = accounts.create_conversation(user_id)
        st.session_state.view = "assistant"
        st.rerun()

    st.markdown("#### Your chats")
    for convo in accounts.list_conversations(user_id)[:20]:
        label = ("● " if convo["id"] == st.session_state.conversation_id
                 else "") + convo["title"]
        if st.button(label, key=f"convo-{convo['id']}",
                     use_container_width=True):
            st.session_state.conversation_id = convo["id"]
            st.session_state.view = "assistant"
            st.rerun()
    with st.expander("Rename or delete this chat"):
        new_title = st.text_input("Chat name", key="rename-chat")
        if st.button("Rename", use_container_width=True) and new_title.strip():
            accounts.rename_conversation(
                user_id, st.session_state.conversation_id, new_title)
            st.rerun()
        if st.button("Delete this chat", use_container_width=True):
            accounts.delete_conversation(
                user_id, st.session_state.conversation_id)
            remaining = accounts.list_conversations(user_id)
            st.session_state.conversation_id = (
                remaining[0]["id"] if remaining
                else accounts.create_conversation(user_id))
            st.rerun()
    st.divider()

    st.markdown("#### Your documents")
    doc_rows = accounts.list_documents(user_id)
    if doc_rows:
        selected = []
        for row in doc_rows:
            when = row["uploaded_at"][:10]
            checked = st.checkbox(
                f"📄 {row['filename']} · {when} · {row['status']}",
                key=f"doc-{row['filename']}")
            if checked:
                selected.append(row["filename"])
        if selected and st.button(
                f"Delete selected ({len(selected)})", use_container_width=True):
            with st.spinner("Removing selected documents…"):
                for name in selected:
                    store.delete_document(name)
                    accounts.delete_document_record(user_id, name)
                    (user_files_dir(user_id) / name).unlink(missing_ok=True)
            st.rerun()
    else:
        st.caption("No documents yet. Upload some, or load the sample "
                   "company policies to try it out.")

    uploaded = st.file_uploader(
        "Upload documents (PDF, text or Markdown)",
        type=["pdf", "txt", "md"], accept_multiple_files=True)
    if uploaded and st.button("Add uploaded documents",
                              use_container_width=True):
        if len(uploaded) > settings.max_upload_files:
            st.error(f"Please upload at most {settings.max_upload_files} "
                     "files at once.")
        else:
            for file in uploaded:
                data = file.getvalue()
                if len(data) > settings.max_upload_mb * 1024 * 1024:
                    st.error(f"{file.name} is larger than "
                             f"{settings.max_upload_mb} MB and was skipped.")
                    accounts.record_document(user_id, file.name,
                                             status="Failed — too large")
                    continue
                with st.spinner(f"Reading and indexing {file.name}…"):
                    with tempfile.TemporaryDirectory() as tmp:
                        path = Path(tmp) / file.name
                        path.write_bytes(data)
                        docs = load_document(path, settings.chunk_size,
                                             settings.chunk_overlap)
                    store.add_documents(docs)
                    (user_files_dir(user_id) / file.name).write_bytes(data)
                    accounts.record_document(user_id, file.name)
            st.success("Your documents are ready to ask about.")
            st.rerun()

    if st.button("Load sample company policies", use_container_width=True):
        with st.spinner("Loading sample company policies…"):
            docs = load_directory(PROJECT_ROOT / "sample_data",
                                  settings.chunk_size,
                                  settings.chunk_overlap)
            store.add_documents(docs)
            for pdf in (PROJECT_ROOT / "sample_data").glob("*.pdf"):
                (user_files_dir(user_id) / pdf.name).write_bytes(
                    pdf.read_bytes())
                accounts.record_document(user_id, pdf.name, source="sample")
        st.success("Sample policies are ready. Ask a question below.")
        st.rerun()

    if is_admin:
        st.divider()
        st.markdown("#### Administrator")
        if st.button("Open admin dashboard", use_container_width=True):
            st.session_state.view = "admin"
            st.rerun()
        if st.button("Back to assistant", use_container_width=True):
            st.session_state.view = "assistant"
            st.rerun()


# --- answer rendering ----------------------------------------------------------
def show_page(filename: str, page: int, key: str) -> None:
    if st.button(f"View {filename} p.{page}", key=key):
        own = user_files_dir(user_id) / filename
        sample = PROJECT_ROOT / "sample_data" / filename
        source = own if own.exists() else (sample if sample.exists() else None)
        if source is None:
            st.info("The original file is not available; the supporting "
                    "text is shown above.")
            return
        try:
            if filename.lower().endswith(".pdf"):
                st.image(render_pdf_page(source, page),
                         caption=f"{filename} — page {page}")
            else:
                st.code(pdf_page_text(source, page)[:4000])
        except Exception:
            st.error("Sorry, that page could not be displayed.")


def render_result(item: dict, idx: int) -> None:
    st.write(item["answer"])
    if item.get("security_events"):
        st.warning("Some suspicious instruction-like text in a source "
                   "document was ignored for your safety.")
    cited = item.get("answer_citations", [])
    if cited:
        with st.expander("✅ Sources for this answer"):
            seen = set()
            for chunk in cited:
                meta = chunk["metadata"]
                st.markdown(f"**[{meta['filename']}, p.{meta['page']}]**")
                st.write(redact_for_display(chunk["text"]))
                key = (meta["filename"], meta["page"])
                if key not in seen:
                    show_page(meta["filename"], int(meta["page"]),
                              f"page-{idx}-{meta['chunk_id']}")
                    seen.add(key)
    # Copy / Regenerate / feedback / download
    cols = st.columns(5)
    with cols[0]:
        if st.button("📋 Copy", key=f"copy-{idx}"):
            components.html(
                "<script>navigator.clipboard && "
                f"navigator.clipboard.writeText({json.dumps(item['answer'])})"
                "</script>", height=0)
            st.caption("Copied — if your browser blocked it, select the "
                       "answer text above to copy manually.")
    with cols[1]:
        if st.button("🔄 Regenerate", key=f"regen-{idx}"):
            ask_question(item["question"])
            st.rerun()
    message_id = item.get("message_id")
    if message_id:
        current = accounts.get_feedback(user_id, message_id)
        with cols[2]:
            if st.button("👍" + (" ✓" if current == 1 else ""),
                         key=f"up-{idx}", help="Helpful"):
                accounts.set_feedback(user_id, message_id, 1)
                st.rerun()
        with cols[3]:
            if st.button("👎" + (" ✓" if current == -1 else ""),
                         key=f"down-{idx}", help="Not helpful"):
                accounts.set_feedback(user_id, message_id, -1)
                st.rerun()
    with cols[4]:
        st.download_button(
            "⬇ PDF", key=f"pdf-{idx}",
            data=conversation_pdf("Assistant response", [item]),
            file_name="assistant-response.pdf", mime="application/pdf")


def admin_dashboard() -> None:
    st.markdown("## Admin dashboard")
    st.caption("Visible to administrators only.")
    tab_eval, tab_security, tab_feedback, tab_settings = st.tabs(
        ["Evaluation", "Security log", "User feedback", "System settings"])
    with tab_eval:
        results_path = PROJECT_ROOT / "eval" / "results.json"
        questions_path = PROJECT_ROOT / "eval" / "questions.json"
        if results_path.exists():
            report = json.loads(results_path.read_text())
            m = report["metrics"]
            st.caption(f"Measured {report['date']} · {report['provider']} / "
                       f"{report['model']} · embeddings: "
                       f"{report['embedding_provider']}")
            cols = st.columns(4)
            cols[0].metric("Retrieval accuracy",
                           f"{m['retrieval_accuracy_pct']}%")
            cols[1].metric("Answer correctness",
                           f"{m['answer_correctness_pct']}%")
            cols[2].metric("Citation quality",
                           f"{m['citation_quality_pct']}%")
            cols[3].metric("Latency mean", f"{m['latency_mean_s']}s",
                           help=f"median {m['latency_median_s']}s · "
                                f"p95 {m['latency_p95_s']}s")
            if "by_category" in report:
                st.markdown("#### By category")
                st.dataframe([{"category": k, **v} for k, v in
                              report["by_category"].items()],
                             use_container_width=True)
            st.markdown("#### Per-question results")
            st.dataframe(
                [{"id": r["id"], "type": r["type"],
                  "correct": r["correctness_ok"],
                  "citation": r["citation_ok"], "retries": r["retries"],
                  "latency_s": r["latency_seconds"]}
                 for r in report["rows"]], use_container_width=True)
            st.caption(report.get("method", ""))
        if questions_path.exists():
            dataset = json.loads(questions_path.read_text())
            st.markdown(f"#### Test dataset ({len(dataset)} questions)")
            st.dataframe(dataset, use_container_width=True)
        st.info("Re-run locally: `python eval/run_eval.py`")
    with tab_security:
        st.caption("Metadata only — suspicious text itself is never shown.")
        events = accounts.list_security_events()
        if events:
            st.dataframe(events, use_container_width=True)
        else:
            st.success("No quarantined content recorded yet.")
    with tab_feedback:
        rows = accounts.list_feedback()
        if rows:
            st.dataframe(rows, use_container_width=True)
        else:
            st.caption("No user feedback yet.")
    with tab_settings:
        st.markdown("#### System settings (read-only here)")
        st.write(f"- LLM provider/model: {settings.llm_provider} / "
                 f"{settings.resolved_model}")
        st.write(f"- Embeddings: {settings.embedding_provider}")
        st.write(f"- Max retries: {settings.max_retries}")
        st.write(f"- Rate limit: {settings.max_queries_per_minute} "
                 "questions/minute per user")
        st.write(f"- Upload limits: {settings.max_upload_files} files, "
                 f"{settings.max_upload_mb} MB each")
        st.markdown("#### Users")
        st.dataframe(accounts.list_users(), use_container_width=True)
        st.caption("Change settings through environment variables and "
                   "redeploy; secrets never appear here.")


# --- main view -----------------------------------------------------------------
if st.session_state.view == "admin" and is_admin:
    admin_dashboard()
    st.stop()

doc_rows = accounts.list_documents(user_id)
ready = store.count() > 0
st.markdown(
    """<div class="hero"><span class="badge">● Online</span>
    <h1>🤖 Enterprise AI Assistant</h1>
    <p>Answers grounded in your documents, with citations to the exact
    source page — or an honest "not enough information".</p></div>""",
    unsafe_allow_html=True)
c1, c2 = st.columns(2)
c1.markdown(f'<div class="stat"><div class="num">{len(doc_rows)}</div>'
            f'<div class="lbl">Your documents</div></div>',
            unsafe_allow_html=True)
c2.markdown(f'<div class="stat"><div class="num '
            f'{"ready" if ready else "empty"}">'
            f'{"Ready" if ready else "Add documents"}</div>'
            f'<div class="lbl">Assistant status</div></div>',
            unsafe_allow_html=True)
st.write("")

messages = current_messages()
if not messages:
    st.markdown("### How can I help you today?")
    suggestions = suggest_questions(store.all_chunks())
    cols = st.columns(2)
    for i, (label, question) in enumerate(suggestions):
        if cols[i % 2].button(label, use_container_width=True,
                              key=f"sug-{i}-{question}"):
            st.session_state.pending_question = question
            st.rerun()

for idx, item in enumerate(messages):
    with st.chat_message("user"):
        st.write(item["question"])
    with st.chat_message("assistant"):
        render_result(item, idx)

if messages:
    st.download_button(
        "⬇ Download this conversation as PDF",
        data=conversation_pdf("Enterprise AI Assistant conversation",
                              messages),
        file_name="conversation.pdf", mime="application/pdf")

question = st.chat_input("Ask about your documents…")
if st.session_state.pending_question:
    question = st.session_state.pending_question
    st.session_state.pending_question = None
if question:
    with st.chat_message("user"):
        st.write(question)
    ask_question(question)
    st.rerun()
