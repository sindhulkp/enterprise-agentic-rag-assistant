"""Accounts, privacy, history, feedback, export, suggestions, memory."""
import os

import pytest

from rag.accounts import AccountStore, hash_password, verify_password
from rag.agent import RAGAgent
from rag.config import Settings
from rag.export import conversation_pdf
from rag.ingest import load_directory
from rag.intent import classify_intent
from rag.llm import LLMClient
from rag.retrieval import HybridRetriever
from rag.store import DocumentStore
from rag.suggestions import suggest_questions


@pytest.fixture()
def accounts(tmp_path, monkeypatch):
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    return AccountStore(tmp_path / "app.db")


def test_password_hashing_and_auth(accounts):
    assert verify_password("secret1", hash_password("secret1"))
    assert not verify_password("wrong", hash_password("secret1"))
    accounts.create_user("alice", "alice-pass")
    assert accounts.authenticate("alice", "alice-pass")["role"] == "user"
    assert accounts.authenticate("alice", "nope") is None
    with pytest.raises(ValueError):
        accounts.create_user("alice", "other-pass")


def test_demo_and_admin_roles(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-secret")
    store = AccountStore(tmp_path / "app.db")
    assert store.authenticate("demo", "demo1234")["role"] == "user"
    assert store.authenticate("admin", "admin-secret")["role"] == "admin"
    assert store.admin_configured


def test_admin_disabled_without_env(accounts):
    assert not accounts.admin_configured
    assert accounts.authenticate("admin", "anything") is None


def test_per_user_privacy(accounts):
    alice = accounts.create_user("alice", "alice-pass")
    bob = accounts.create_user("bob", "bob-pass-1")
    accounts.record_document(alice["id"], "alice.pdf")
    convo = accounts.create_conversation(alice["id"])
    accounts.add_message(alice["id"], convo, {
        "question": "Leave?", "answer": "20 days [leave_policy.pdf, p.1]"})
    # Bob sees none of Alice's documents, chats or messages.
    assert accounts.list_documents(bob["id"]) == []
    assert accounts.list_conversations(bob["id"]) == []
    assert accounts.list_messages(bob["id"], convo) == []
    assert not accounts.rename_conversation(bob["id"], convo, "hacked")
    assert not accounts.delete_conversation(bob["id"], convo)
    with pytest.raises(PermissionError):
        accounts.add_message(bob["id"], convo,
                             {"question": "x", "answer": "y"})


def test_chat_history_crud_and_feedback(accounts):
    user = accounts.create_user("carol", "carol-pass")
    convo = accounts.create_conversation(user["id"])
    mid = accounts.add_message(user["id"], convo, {
        "question": "How many leave days?",
        "answer": "20 days [leave_policy.pdf, p.1]",
        "answer_citations": [{"metadata": {"filename": "leave_policy.pdf",
                                           "page": 1}}]})
    assert accounts.list_conversations(user["id"])[0]["title"].startswith(
        "How many")
    assert accounts.rename_conversation(user["id"], convo, "Leave chat")
    assert accounts.list_conversations(user["id"])[0]["title"] == "Leave chat"
    accounts.set_feedback(user["id"], mid, 1)
    assert accounts.get_feedback(user["id"], mid) == 1
    accounts.set_feedback(user["id"], mid, -1)
    assert accounts.list_feedback()[0]["rating"] == -1
    assert accounts.delete_conversation(user["id"], convo)
    assert accounts.list_messages(user["id"], convo) == []


def test_document_records_dates_status_delete(accounts):
    user = accounts.create_user("dana", "dana-pass")
    accounts.record_document(user["id"], "a.pdf")
    accounts.record_document(user["id"], "b.pdf", status="Failed — too large")
    rows = accounts.list_documents(user["id"])
    assert {r["filename"] for r in rows} == {"a.pdf", "b.pdf"}
    assert all(r["uploaded_at"] for r in rows)
    accounts.delete_document_record(user["id"], "a.pdf")
    assert [r["filename"] for r in accounts.list_documents(user["id"])] == ["b.pdf"]


def test_pdf_export_with_citations():
    pdf = conversation_pdf("Chat", [{
        "question": "Leave days?", "answer": "20 days [leave_policy.pdf, p.1]",
        "answer_citations": [{"metadata": {"filename": "leave_policy.pdf",
                                           "page": 1}}]}])
    assert pdf.startswith(b"%PDF") and len(pdf) > 800


def test_suggestions_from_documents():
    chunks = [{"text": "Annual leave is 20 days. Remote work rules apply.",
               "metadata": {"filename": "leave_policy.pdf", "page": 1}}]
    questions = [q for _, q in suggest_questions(chunks)]
    assert any("leave" in q.lower() for q in questions)
    starters = [q for _, q in suggest_questions([])]
    assert starters and all(q for q in starters)


def test_greeting_and_general_intent():
    for text in ("Hi", "Hello", "Good morning", "hey!"):
        assert classify_intent(text).intent == "greeting"
    assert classify_intent("What can you do?").intent == "general"
    assert classify_intent("How many leave days do I get?").intent == "document"


@pytest.fixture()
def agent(tmp_path):
    settings = Settings(llm_provider="mock")
    store = DocumentStore(settings, persist_dir=tmp_path / "chroma")
    from rag.config import PROJECT_ROOT
    store.add_documents(load_directory(
        PROJECT_ROOT / "sample_data", settings.chunk_size,
        settings.chunk_overlap))
    return RAGAgent(HybridRetriever(store), LLMClient(settings), settings)


def test_greeting_without_documents(tmp_path):
    settings = Settings(llm_provider="mock")
    store = DocumentStore(settings, persist_dir=tmp_path / "empty")
    empty_agent = RAGAgent(HybridRetriever(store), LLMClient(settings),
                           settings)
    result = empty_agent.ask("Good morning")
    assert result["intent"] == "greeting" and not result["chunks"]


def test_followup_uses_conversation_memory(agent):
    first = agent.ask("How many annual leave days do I get?")
    follow = agent.ask("What about part-time employees?",
                       history=[{"question": first["question"],
                                 "answer": first["answer"]}])
    assert follow["intent"] == "document"
    assert follow["chunks"], "follow-up should search with context"
    files = {c["metadata"]["filename"] for c in follow["chunks"]}
    assert "leave_policy.pdf" in files


def test_theme_persistence(accounts):
    user = accounts.create_user("erin", "erin-pass")
    accounts.set_theme(user["id"], "light")
    assert accounts.get_user("erin")["theme"] == "light"
