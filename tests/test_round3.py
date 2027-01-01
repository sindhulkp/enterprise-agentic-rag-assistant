"""Round-3: demo privacy, clean answers, greetings, partial reasoning."""
import pytest

from rag.accounts import AccountStore
from rag.agent import GenerationCancelled, RAGAgent, is_partial_question
from rag.citations import (answer_heading, readable_name,
                           short_source_label, strip_inline_citations,
                           supporting_paragraph)
from rag.config import PROJECT_ROOT, Settings
from rag.ingest import load_directory
from rag.intent import greeting_response
from rag.llm import LLMClient
from rag.retrieval import HybridRetriever
from rag.store import DocumentStore


@pytest.fixture()
def accounts(tmp_path, monkeypatch):
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    return AccountStore(tmp_path / "app.db")


@pytest.fixture()
def agent(tmp_path):
    settings = Settings(llm_provider="mock")
    store = DocumentStore(settings, persist_dir=tmp_path / "chroma")
    store.add_documents(load_directory(
        PROJECT_ROOT / "sample_data", settings.chunk_size,
        settings.chunk_overlap))
    return RAGAgent(HybridRetriever(store), LLMClient(settings), settings)


def test_demo_sessions_are_isolated(accounts):
    first = accounts.create_demo_session()
    second = accounts.create_demo_session()
    assert first["id"] != second["id"]
    assert first["role"] == second["role"] == "demo"
    accounts.record_document(first["id"], "leave_policy.pdf",
                             source="sample")
    convo = accounts.create_conversation(first["id"])
    accounts.add_message(first["id"], convo,
                         {"question": "Leave?", "answer": "20 days"})
    # Second visitor sees nothing of the first; registered users neither.
    assert accounts.list_documents(second["id"]) == []
    assert accounts.list_conversations(second["id"]) == []
    assert accounts.list_messages(second["id"], convo) == []
    registered = accounts.create_user("frank", "frank-pass")
    assert accounts.list_conversations(registered["id"]) == []
    # Demo cleanup removes everything.
    accounts.delete_user_cascade(first["id"])
    assert accounts.get_user(first["username"]) is None
    assert accounts.list_documents(first["id"]) == []


def test_forgot_password_admin_assisted(accounts):
    accounts.create_user("gina", "gina-pass")
    accounts.request_password_reset("gina")
    accounts.request_password_reset("nobody")  # silent, no leak
    rows = accounts.list_password_resets()
    assert len(rows) == 1 and rows[0]["username"] == "gina"
    token = rows[0]["token"]
    assert not accounts.reset_password_with_token("gina", "wrong", "new-pass1")
    assert accounts.reset_password_with_token("gina", token, "new-pass1")
    assert accounts.authenticate("gina", "new-pass1")
    # Token is single-use.
    assert not accounts.reset_password_with_token("gina", token, "other-pass")


def test_greeting_is_brief_and_natural(agent):
    assert greeting_response("Hi") == "Hi! How can I help you today?"
    assert greeting_response("Good morning").startswith("Good morning!")
    result = agent.ask("Hi")
    assert result["answer"] == "Hi! How can I help you today?"
    assert "upload" not in result["answer"].lower()
    assert not result["chunks"]


def test_partial_question_reasoning(agent):
    assert is_partial_question("Can I take leave tomorrow?")
    result = agent.ask("Can I take leave tomorrow?")
    assert result["partial"] and result["sufficient"]
    assert "do not have enough information" not in result["answer"].lower()
    assert "cannot verify" in result["answer"].lower()
    assert "manager" in result["answer"].lower()
    assert result["answer_citations"], "policy part must be cited"
    files = {c["metadata"]["filename"]
             for c in result["answer_citations"]}
    assert "leave_policy.pdf" in files


def test_unanswerable_still_honest(agent):
    result = agent.ask("What is the pet policy?")
    assert not result["partial"]
    assert "do not have enough information" in result["answer"].lower()


def test_clean_citation_display():
    assert readable_name("leave_policy.pdf") == "Leave Policy"
    assert readable_name("it_security_policy.pdf") == "IT Security Policy"
    meta = {"filename": "leave_policy.pdf", "page": 1}
    assert short_source_label(meta) == "Leave Policy · Page 1"
    answer = ("Full-time employees receive 20 days of paid annual leave "
              "per year [leave_policy.pdf, p.1].")
    shown = strip_inline_citations(answer)
    assert "leave_policy.pdf" not in shown and shown.endswith("per year.")
    assert answer_heading([{"metadata": meta}]) == "Leave Policy"
    para = supporting_paragraph(
        "Leave Policy (SAMPLE DOCUMENT) Version 4.2, effective Jan 1. "
        "Owner: People Operations. 1. Annual leave Full-time employees "
        "receive 20 days.")
    assert "SAMPLE" not in para and "20 days" in para


def test_security_events_logged_not_in_answer(agent, accounts):
    result = agent.ask("How many annual leave days do I get?")
    # No banner text is ever part of the answer itself.
    assert "suspicious" not in result["answer"].lower()
    if result["security_events"]:
        user = accounts.create_user("henry", "henry-pass")
        accounts.record_security_events(user["id"],
                                        result["security_events"])
        assert accounts.list_security_events()


def test_cancel_between_steps(agent):
    with pytest.raises(GenerationCancelled):
        agent.ask("How many annual leave days do I get?",
                  cancel_check=lambda: True)


def test_app_has_icon_actions_no_security_banner():
    source = (PROJECT_ROOT / "app.py").read_text()
    assert "Some suspicious instruction-like text" not in source
    for icon in (":material/content_copy:", ":material/refresh:",
                 ":material/thumb_up:", ":material/thumb_down:",
                 ":material/picture_as_pdf:"):
        assert icon in source
    assert 'help="Copy answer"' in source
    assert "create_demo_session" in source
    assert 'submit_mode="stop"' in source
    assert 'accept_file="multiple"' in source
