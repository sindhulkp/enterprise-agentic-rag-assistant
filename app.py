"""Streamlit UI for the Enterprise AI Assistant.

Clean user dashboard (chat, documents, history) with a separate
admin-only dashboard for evaluation, security log and system settings.
Per-user accounts: documents, index and chat history are private to
the logged-in user. Every demo visitor gets a fresh, isolated demo
session with sample documents auto-loaded.

Run: streamlit run app.py
Author: Sindhuja Lakkapally
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

sys.path.insert(0, str(Path(__file__).parent / "src"))

from rag.accounts import AccountStore
from rag.agent import GenerationCancelled, RAGAgent
from rag.citations import (answer_heading, readable_name,
                           short_source_label, strip_inline_citations,
                           supporting_paragraph)
from rag.config import PROJECT_ROOT, Settings
from rag.export import conversation_pdf
from rag.ingest import load_directory, load_document
from rag.llm import LLMClient
from rag.pageview import pdf_page_text, render_pdf_page
from rag.retrieval import HybridRetriever
from rag.security import redact_for_display
from rag.store import DocumentStore
from rag.suggestions import suggest_questions
from rag.theme import theme_css

st.set_page_config(page_title="Enterprise AI Assistant", layout="wide",
                   initial_sidebar_state="expanded")

settings = Settings()
accounts = AccountStore()
DATA_DIR = PROJECT_ROOT / "data" / "users"


def apply_theme(theme: str) -> None:
    st.markdown(theme_css(theme), unsafe_allow_html=True)


# --- session state -----------------------------------------------------------
for key, default in [("user", None), ("conversation_id", None),
                     ("pending_question", None), ("query_times", []),
                     ("view", "assistant"), ("theme", "dark"),
                     ("viewed_pages", {}), ("open_source", None),
                     ("cancel_requested", False),
                     ("suggestions_cache", {})]:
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


def load_samples(user_id: int) -> None:
    store = get_store(user_id)
    docs = load_directory(PROJECT_ROOT / "sample_data",
                          settings.chunk_size, settings.chunk_overlap)
    store.add_documents(docs)
    for pdf in (PROJECT_ROOT / "sample_data").glob("*.pdf"):
        (user_files_dir(user_id) / pdf.name).write_bytes(pdf.read_bytes())
        accounts.record_document(user_id, pdf.name, source="sample")


def start_demo() -> None:
    """Fresh isolated demo session per visitor, samples auto-loaded."""
    for old_id in accounts.purge_demo_sessions(max_age_hours=24):
        shutil.rmtree(DATA_DIR / str(old_id), ignore_errors=True)
    demo = accounts.create_demo_session()
    with st.spinner("Preparing your private demo…"):
        load_samples(demo["id"])
    st.session_state.user = demo
    st.session_state.conversation_id = accounts.create_conversation(demo["id"])
    st.session_state.view = "assistant"
    st.rerun()


def end_session() -> None:
    """Log out; demo workspaces are deleted so nothing leaks to others."""
    current = st.session_state.user
    if current and current.get("role") == "demo":
        accounts.delete_user_cascade(current["id"])
        shutil.rmtree(DATA_DIR / str(current["id"]), ignore_errors=True)
        get_store.clear()
    st.session_state.user = None
    st.session_state.conversation_id = None
    st.session_state.viewed_pages = {}
    st.session_state.open_source = None
    st.session_state.view = "assistant"
    st.rerun()


# --- login -------------------------------------------------------------------
def login_screen() -> None:
    apply_theme(st.session_state.theme)
    _, center, _ = st.columns([1, 1.4, 1])
    with center:
        st.markdown(
            """<div class="hero"><span class="badge">● Online</span>
            <h1>Enterprise AI Assistant</h1>
            <p>Answers from your company documents, with sources.</p></div>""",
            unsafe_allow_html=True)
        if st.button("Try the demo", type="primary",
                     use_container_width=True,
                     help="Private demo session with sample policies, "
                          "loaded automatically"):
            start_demo()
        st.caption("The demo is private to you — a fresh session with "
                   "sample policies, no sign-up needed.")
        tab_login, tab_signup = st.tabs(["Log in", "Create account"])
        with tab_login:
            username = st.text_input("Username", key="login-user")
            password = st.text_input("Password", type="password",
                                     key="login-pw")
            if st.button("Log in", use_container_width=True):
                if not username.strip() or not password:
                    st.error("Enter your username and password.")
                else:
                    user = accounts.authenticate(username, password)
                    if user:
                        st.session_state.user = user
                        st.session_state.theme = user.get("theme", "dark")
                        st.session_state.conversation_id = None
                        st.rerun()
                    st.error("Incorrect username or password. "
                             "Please try again.")
            with st.expander("Forgot password?"):
                st.caption(
                    "This deployment has no email service, so resets are "
                    "admin-assisted: request a reset here, then ask your "
                    "administrator for the one-time token from the admin "
                    "dashboard.")
                reset_user = st.text_input("Your username",
                                           key="reset-user")
                if st.button("Request password reset",
                             use_container_width=True):
                    if reset_user.strip():
                        accounts.request_password_reset(reset_user)
                    st.success("If that account exists, a reset token is "
                               "now waiting in the admin dashboard.")
                token = st.text_input("One-time token from your admin",
                                      key="reset-token")
                new_pw = st.text_input("New password (6+ characters)",
                                       type="password", key="reset-pw")
                if st.button("Set new password", use_container_width=True):
                    if accounts.reset_password_with_token(
                            reset_user, token, new_pw):
                        st.success("Password updated. You can log in now.")
                    else:
                        st.error("That token is invalid or expired, or "
                                 "the password is too short.")
        with tab_signup:
            new_user = st.text_input("Choose a username (3+ characters)",
                                     key="signup-user")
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
is_demo = user["role"] == "demo"
store = get_store(user_id)
apply_theme(st.session_state.theme)

if st.session_state.conversation_id is None:
    existing = accounts.list_conversations(user_id)
    st.session_state.conversation_id = (
        existing[0]["id"] if existing
        else accounts.create_conversation(user_id))


def current_messages() -> list[dict]:
    return accounts.list_messages(user_id, st.session_state.conversation_id)


def ingest_files(files) -> None:
    """Index uploaded/attached files into this user's private workspace."""
    if len(files) > settings.max_upload_files:
        st.error(f"Please upload at most {settings.max_upload_files} "
                 "files at once.")
        return
    for file in files:
        data = file.getvalue()
        if len(data) > settings.max_upload_mb * 1024 * 1024:
            st.error(f"{file.name} is larger than "
                     f"{settings.max_upload_mb} MB and was skipped.")
            accounts.record_document(user_id, file.name,
                                     status="Failed — too large")
            continue
        with st.spinner(f"Reading {readable_name(file.name)}…"):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / file.name
                path.write_bytes(data)
                docs = load_document(path, settings.chunk_size,
                                     settings.chunk_overlap)
            store.add_documents(docs)
            (user_files_dir(user_id) / file.name).write_bytes(data)
            accounts.record_document(user_id, file.name)
    st.session_state.suggestions_cache = {}


def ask_question(question: str) -> None:
    if rate_limited():
        st.error("You're asking questions very quickly. "
                 "Please wait a moment and try again.")
        return
    st.session_state.query_times.append(time.time())
    st.session_state.cancel_requested = False
    history = [{"question": m["question"], "answer": m["answer"]}
               for m in current_messages()]
    try:
        with st.spinner("Reading your documents…"):
            result = get_agent(user_id).ask(
                question, history=history,
                cancel_check=lambda: st.session_state.cancel_requested)
    except GenerationCancelled:
        st.info("Stopped. Ask again whenever you're ready.")
        return
    except RuntimeError:
        st.error("Live answers are not available right now. "
                 "Please try again in a little while.")
        return
    accounts.add_message(user_id, st.session_state.conversation_id, result)
    if result.get("security_events"):
        # Handled safely in the backend: admin security log only, no
        # banner in the user's answer.
        accounts.record_security_events(user_id, result["security_events"])


# --- sidebar -----------------------------------------------------------------
with st.sidebar:
    st.markdown("### Enterprise AI Assistant")
    with st.popover(":material/account_circle: Profile",
                    use_container_width=True):
        st.caption("Demo session (private to you)" if is_demo
                   else f"Signed in as **{user['username']}**"
                   + (" (administrator)" if is_admin else ""))
        theme_label = st.radio(
            "Appearance", ["Dark", "Light"], horizontal=True,
            key="appearance-radio",
            index=0 if st.session_state.theme == "dark" else 1)
        chosen_theme = theme_label.lower()
        if chosen_theme != st.session_state.theme:
            st.session_state.theme = chosen_theme
            if not is_demo:
                accounts.set_theme(user_id, chosen_theme)
            st.rerun()
        if is_admin:
            if st.button("Open admin dashboard", use_container_width=True):
                st.session_state.view = "admin"
                st.rerun()
            if st.button("Back to assistant", use_container_width=True):
                st.session_state.view = "assistant"
                st.rerun()
        if st.button("Log out", use_container_width=True):
            end_session()

    if st.button(":material/add: New chat", use_container_width=True):
        st.session_state.conversation_id = accounts.create_conversation(user_id)
        st.session_state.view = "assistant"
        st.rerun()

    st.markdown("#### Chats")
    for convo in accounts.list_conversations(user_id)[:20]:
        title = convo["title"]
        short = title if len(title) <= 30 else title[:29] + "…"
        cols = st.columns([5, 1])
        marker = "● " if convo["id"] == st.session_state.conversation_id else ""
        if cols[0].button(marker + short, key=f"convo-{convo['id']}",
                          use_container_width=True, help=title):
            st.session_state.conversation_id = convo["id"]
            st.session_state.view = "assistant"
            st.rerun()
        with cols[1].popover("⋮", help="Rename or delete"):
            new_title = st.text_input("Chat name", value=title,
                                      key=f"rename-{convo['id']}")
            if st.button("Rename", key=f"rename-btn-{convo['id']}",
                         use_container_width=True) and new_title.strip():
                accounts.rename_conversation(user_id, convo["id"], new_title)
                st.rerun()
            if st.button("Delete", key=f"delete-btn-{convo['id']}",
                         use_container_width=True):
                accounts.delete_conversation(user_id, convo["id"])
                if convo["id"] == st.session_state.conversation_id:
                    remaining = accounts.list_conversations(user_id)
                    st.session_state.conversation_id = (
                        remaining[0]["id"] if remaining
                        else accounts.create_conversation(user_id))
                st.rerun()

    st.markdown("#### Documents")
    doc_rows = accounts.list_documents(user_id)
    if doc_rows:
        for row in doc_rows:
            st.markdown(f"{readable_name(row['filename'])}")
    else:
        st.caption("No documents yet.")
    with st.expander("Manage documents"):
        if doc_rows:
            selected = []
            for row in doc_rows:
                checked = st.checkbox(
                    f"{readable_name(row['filename'])} · "
                    f"{row['uploaded_at'][:10]} · {row['status']}",
                    key=f"doc-{row['filename']}", help=row["filename"])
                if checked:
                    selected.append(row["filename"])
            if selected and st.button(
                    f"Delete selected ({len(selected)})",
                    use_container_width=True):
                with st.spinner("Removing selected documents…"):
                    for name in selected:
                        store.delete_document(name)
                        accounts.delete_document_record(user_id, name)
                        (user_files_dir(user_id) / name).unlink(
                            missing_ok=True)
                st.session_state.suggestions_cache = {}
                st.rerun()
        uploaded = st.file_uploader(
            "Upload documents (PDF, text or Markdown)",
            type=["pdf", "txt", "md"], accept_multiple_files=True)
        if uploaded and st.button("Add uploaded documents",
                                  use_container_width=True):
            ingest_files(uploaded)
            st.success("Your documents are ready to ask about.")
            st.rerun()
        if st.button("Load sample company policies",
                     use_container_width=True):
            with st.spinner("Loading sample company policies…"):
                load_samples(user_id)
            st.session_state.suggestions_cache = {}
            st.rerun()


# --- answer rendering ----------------------------------------------------------
def show_page(filename: str, page: int, key: str) -> None:
    """View the complete source page (kept in session across reruns)."""
    state_key = f"{st.session_state.conversation_id}:{key}"
    if st.button("View full page", key=key,
                 help=f"Open {readable_name(filename)}, page {page}"):
        own = user_files_dir(user_id) / filename
        sample = PROJECT_ROOT / "sample_data" / filename
        source = own if own.exists() else (sample if sample.exists() else None)
        if source is None:
            st.session_state.viewed_pages[state_key] = {
                "kind": "missing", "filename": filename, "page": page}
        else:
            try:
                if filename.lower().endswith(".pdf"):
                    st.session_state.viewed_pages[state_key] = {
                        "kind": "image", "filename": filename, "page": page,
                        "data": render_pdf_page(source, page)}
                else:
                    st.session_state.viewed_pages[state_key] = {
                        "kind": "text", "filename": filename, "page": page,
                        "data": pdf_page_text(source, page)[:4000]}
            except Exception:
                st.session_state.viewed_pages[state_key] = {
                    "kind": "error", "filename": filename, "page": page}
    viewed = st.session_state.viewed_pages.get(state_key)
    if not viewed:
        return
    if viewed["kind"] == "image":
        st.image(viewed["data"], use_container_width=True,
                 caption=short_source_label(
                     {"filename": viewed["filename"], "page": viewed["page"]}))
    elif viewed["kind"] == "text":
        st.code(viewed["data"])
    elif viewed["kind"] == "missing":
        st.info("The original file is not available; the supporting "
                "text is shown above.")
    else:
        st.error("Sorry, that page could not be displayed.")
    if st.button("Hide page", key=f"hide-{key}"):
        st.session_state.viewed_pages.pop(state_key, None)
        st.rerun()


def render_result(item: dict, idx: int) -> None:
    cited = item.get("answer_citations", [])
    heading = answer_heading(cited, item.get("question", ""))
    if heading:
        st.markdown(f"**{heading}**")
    st.write(strip_inline_citations(item["answer"]))
    # Short clickable sources below the answer; supporting paragraph only.
    seen = set()
    for chunk in cited:
        meta = chunk["metadata"]
        key = (meta["filename"], int(meta["page"]))
        if key in seen:
            continue
        seen.add(key)
        source_id = f"{idx}-{meta['filename']}-{meta['page']}"
        if st.button(short_source_label(meta),
                     key=f"source-{source_id}",
                     help="Show the supporting text"):
            st.session_state.open_source = (
                None if st.session_state.open_source == source_id
                else source_id)
        if st.session_state.open_source == source_id:
            st.caption(supporting_paragraph(
                redact_for_display(chunk["text"])))
            show_page(meta["filename"], int(meta["page"]),
                      f"page-{idx}-{meta['chunk_id']}")
    # Compact icon-only actions with hover tooltips.
    cols = st.columns([1, 1, 1, 1, 1, 7])
    with cols[0]:
        if st.button(":material/content_copy:", key=f"copy-{idx}",
                     help="Copy answer"):
            components.html(
                "<script>navigator.clipboard && "
                f"navigator.clipboard.writeText({json.dumps(strip_inline_citations(item['answer']))})"
                "</script>", height=0)
            st.caption("Copied.")
    with cols[1]:
        if st.button(":material/refresh:", key=f"regen-{idx}",
                     help="Regenerate answer"):
            ask_question(item["question"])
            st.rerun()
    message_id = item.get("message_id")
    if message_id:
        current = accounts.get_feedback(user_id, message_id)
        with cols[2]:
            if st.button(":material/thumb_up:", key=f"up-{idx}",
                         help="Helpful" + (" (selected)" if current == 1
                                            else "")):
                accounts.set_feedback(user_id, message_id, 1)
                st.rerun()
        with cols[3]:
            if st.button(":material/thumb_down:", key=f"down-{idx}",
                         help="Not helpful" + (" (selected)"
                                                if current == -1 else "")):
                accounts.set_feedback(user_id, message_id, -1)
                st.rerun()
    with cols[4]:
        st.download_button(
            ":material/picture_as_pdf:", key=f"pdf-{idx}", help="Download PDF",
            data=conversation_pdf("Assistant response", [item]),
            file_name="assistant-response.pdf", mime="application/pdf")


def admin_dashboard() -> None:
    st.markdown("## Admin dashboard")
    st.caption("Visible to administrators only.")
    (tab_eval, tab_security, tab_feedback,
     tab_resets, tab_settings) = st.tabs(
        ["Evaluation", "Security log", "User feedback",
         "Password resets", "System settings"])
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
        st.caption("Metadata only — suspicious text itself is never shown. "
                   "Handled threats are recorded here instead of shown "
                   "to users.")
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
    with tab_resets:
        st.caption("Give the one-time token to the user through a trusted "
                   "channel. Tokens expire after 24 hours and work once.")
        rows = accounts.list_password_resets()
        if rows:
            st.dataframe(rows, use_container_width=True)
        else:
            st.caption("No pending password resets.")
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
    <h1>Enterprise AI Assistant</h1>
    <p>Answers grounded in your documents, with sources.</p></div>""",
    unsafe_allow_html=True)
st.caption(f"{len(doc_rows)} document(s) · "
           f"{'Ready' if ready else 'Add documents to begin'}")

messages = current_messages()
if not messages:
    st.markdown("### How can I help you today?")
    cache_key = (user_id, tuple(r["filename"] for r in doc_rows))
    if cache_key not in st.session_state.suggestions_cache:
        st.session_state.suggestions_cache = {
            cache_key: suggest_questions(store.all_chunks())}
    suggestions = st.session_state.suggestions_cache[cache_key]
    cols = st.columns(2)
    for i, (label, question) in enumerate(suggestions):
        if cols[i % 2].button(label, use_container_width=True,
                              key=f"sug-{i}-{question}"):
            st.session_state.pending_question = question
            st.rerun()

for idx, item in enumerate(messages):
    with st.chat_message("user", avatar=":material/person:"):
        st.write(item["question"])
    with st.chat_message("assistant", avatar=":material/smart_toy:"):
        render_result(item, idx)

if messages:
    st.download_button(
        ":material/download: Download conversation as PDF",
        data=conversation_pdf("Enterprise AI Assistant conversation",
                              messages),
        file_name="conversation.pdf", mime="application/pdf")

# Larger multiline input with attachment icon and native Stop while a
# response is being generated (submit_mode="stop"). Cancellation is also
# checked between agent steps; an LLM call already in flight finishes
# server-side but its answer is discarded.
chat_value = st.chat_input(
    "Ask about your documents…  (Shift+Enter for a new line)",
    accept_file="multiple", file_type=["pdf", "txt", "md"],
    submit_mode="stop")
question = None
attachments = []
if chat_value is not None:
    if isinstance(chat_value, str):
        question = chat_value
    else:
        question = chat_value.text
        attachments = list(chat_value.files or [])
if st.session_state.pending_question:
    question = st.session_state.pending_question
    st.session_state.pending_question = None
if attachments:
    ingest_files(attachments)
    if not (question or "").strip():
        question = ("Summarize the document(s) I just attached and list "
                    "the key points.")
if question and question.strip():
    with st.chat_message("user", avatar=":material/person:"):
        st.write(question)
    ask_question(question.strip())
    st.rerun()
