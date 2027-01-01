"""User accounts, per-user documents/chats/feedback (SQLite).

Demo-grade authentication for a portfolio deployment: passwords are hashed
with PBKDF2-HMAC-SHA256 + per-user salt, roles are ``user``/``admin``, and
every document, conversation and feedback row is scoped to its owner.
This is NOT enterprise SSO; see README limitations.

Author: Sindhuja Lakkapally
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import PROJECT_ROOT

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "demo1234"  # clearly-labelled public demo account (README)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()
    return f"pbkdf2${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, _ = stored.split("$", 2)
    except ValueError:
        return False
    return hmac.compare_digest(hash_password(password, salt), stored)


class AccountStore:
    """SQLite-backed store for users, documents, chats and feedback."""

    def __init__(self, db_path: str | Path | None = None):
        path = Path(db_path or os.getenv(
            "APP_DB_PATH", PROJECT_ROOT / "data" / "app.db"))
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = path
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        self._seed_accounts()

    def _init_schema(self) -> None:
        self._conn.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user',
            theme TEXT NOT NULL DEFAULT 'dark', created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS documents(
            id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL,
            filename TEXT NOT NULL, uploaded_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Ready', source TEXT NOT NULL DEFAULT 'upload',
            UNIQUE(user_id, filename));
        CREATE TABLE IF NOT EXISTS conversations(
            id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL,
            title TEXT NOT NULL, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS messages(
            id INTEGER PRIMARY KEY, conversation_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, question TEXT NOT NULL,
            answer TEXT NOT NULL, result_json TEXT NOT NULL,
            created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS feedback(
            id INTEGER PRIMARY KEY, message_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, rating INTEGER NOT NULL,
            created_at TEXT NOT NULL, UNIQUE(message_id, user_id));
        CREATE TABLE IF NOT EXISTS password_resets(
            id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL,
            token_hash TEXT NOT NULL, created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS security_events(
            id INTEGER PRIMARY KEY, user_id INTEGER, event_json TEXT NOT NULL,
            created_at TEXT NOT NULL);
        """)
        self._conn.commit()

    # -- accounts -----------------------------------------------------------
    def _seed_accounts(self) -> None:
        if not self.get_user(DEMO_USERNAME):
            self.create_user(DEMO_USERNAME, DEMO_PASSWORD, role="user")
        admin_user = os.getenv("ADMIN_USERNAME", "admin")
        admin_pw = os.getenv("ADMIN_PASSWORD")
        if admin_pw:
            existing = self.get_user(admin_user)
            if existing:
                self._conn.execute(
                    "UPDATE users SET password_hash=?, role='admin' WHERE id=?",
                    (hash_password(admin_pw), existing["id"]))
                self._conn.commit()
            else:
                self.create_user(admin_user, admin_pw, role="admin")

    @property
    def admin_configured(self) -> bool:
        return bool(os.getenv("ADMIN_PASSWORD"))

    def create_user(self, username: str, password: str,
                    role: str = "user") -> dict:
        username = username.strip().lower()
        if len(username) < 3 or len(password) < 6:
            raise ValueError(
                "Username needs 3+ characters, password 6+ characters.")
        try:
            cur = self._conn.execute(
                "INSERT INTO users(username,password_hash,role,created_at)"
                " VALUES(?,?,?,?)",
                (username, hash_password(password), role, _now()))
            self._conn.commit()
        except sqlite3.IntegrityError:
            raise ValueError("That username is already taken.") from None
        return self.get_user(username) | {"id": cur.lastrowid}

    def get_user(self, username: str) -> dict | None:
        row = self._conn.execute(
            "SELECT id,username,role,theme,created_at FROM users"
            " WHERE username=?", (username.strip().lower(),)).fetchone()
        return dict(row) if row else None

    def authenticate(self, username: str, password: str) -> dict | None:
        row = self._conn.execute(
            "SELECT * FROM users WHERE username=?",
            (username.strip().lower(),)).fetchone()
        if row and verify_password(password, row["password_hash"]):
            return {k: row[k] for k in
                    ("id", "username", "role", "theme", "created_at")}
        return None

    def set_theme(self, user_id: int, theme: str) -> None:
        self._conn.execute("UPDATE users SET theme=? WHERE id=?",
                           (theme, user_id))
        self._conn.commit()

    def list_users(self) -> list[dict]:
        return [dict(r) for r in self._conn.execute(
            "SELECT id,username,role,created_at FROM users ORDER BY id")]

    # -- documents ----------------------------------------------------------
    def record_document(self, user_id: int, filename: str,
                        status: str = "Ready", source: str = "upload") -> None:
        self._conn.execute(
            "INSERT INTO documents(user_id,filename,uploaded_at,status,source)"
            " VALUES(?,?,?,?,?) ON CONFLICT(user_id,filename) DO UPDATE SET"
            " uploaded_at=excluded.uploaded_at, status=excluded.status,"
            " source=excluded.source",
            (user_id, filename, _now(), status, source))
        self._conn.commit()

    def list_documents(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self._conn.execute(
            "SELECT filename,uploaded_at,status,source FROM documents"
            " WHERE user_id=? ORDER BY uploaded_at DESC", (user_id,))]

    def delete_document_record(self, user_id: int, filename: str) -> None:
        self._conn.execute(
            "DELETE FROM documents WHERE user_id=? AND filename=?",
            (user_id, filename))
        self._conn.commit()

    def clear_documents(self, user_id: int) -> None:
        self._conn.execute("DELETE FROM documents WHERE user_id=?", (user_id,))
        self._conn.commit()

    # -- conversations ------------------------------------------------------
    def create_conversation(self, user_id: int, title: str = "New chat") -> int:
        cur = self._conn.execute(
            "INSERT INTO conversations(user_id,title,created_at,updated_at)"
            " VALUES(?,?,?,?)", (user_id, title[:80], _now(), _now()))
        self._conn.commit()
        return cur.lastrowid

    def list_conversations(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self._conn.execute(
            "SELECT id,title,created_at,updated_at FROM conversations"
            " WHERE user_id=? ORDER BY updated_at DESC", (user_id,))]

    def _owns_conversation(self, user_id: int, conversation_id: int) -> bool:
        return self._conn.execute(
            "SELECT 1 FROM conversations WHERE id=? AND user_id=?",
            (conversation_id, user_id)).fetchone() is not None

    def rename_conversation(self, user_id: int, conversation_id: int,
                            title: str) -> bool:
        if not self._owns_conversation(user_id, conversation_id):
            return False
        self._conn.execute(
            "UPDATE conversations SET title=?,updated_at=? WHERE id=?",
            (title.strip()[:80] or "Untitled", _now(), conversation_id))
        self._conn.commit()
        return True

    def delete_conversation(self, user_id: int, conversation_id: int) -> bool:
        if not self._owns_conversation(user_id, conversation_id):
            return False
        self._conn.execute("DELETE FROM messages WHERE conversation_id=?",
                           (conversation_id,))
        self._conn.execute("DELETE FROM conversations WHERE id=?",
                           (conversation_id,))
        self._conn.commit()
        return True

    def add_message(self, user_id: int, conversation_id: int,
                    result: dict) -> int:
        if not self._owns_conversation(user_id, conversation_id):
            raise PermissionError("Conversation does not belong to this user.")
        cur = self._conn.execute(
            "INSERT INTO messages(conversation_id,user_id,question,answer,"
            "result_json,created_at) VALUES(?,?,?,?,?,?)",
            (conversation_id, user_id, result["question"], result["answer"],
             json.dumps(result, default=str), _now()))
        title_row = self._conn.execute(
            "SELECT title FROM conversations WHERE id=?",
            (conversation_id,)).fetchone()
        title = title_row["title"]
        if title in ("New chat", "Untitled"):
            title = result["question"][:60]
        self._conn.execute(
            "UPDATE conversations SET title=?,updated_at=? WHERE id=?",
            (title, _now(), conversation_id))
        self._conn.commit()
        return cur.lastrowid

    def list_messages(self, user_id: int, conversation_id: int) -> list[dict]:
        if not self._owns_conversation(user_id, conversation_id):
            return []
        rows = self._conn.execute(
            "SELECT id,result_json,created_at FROM messages"
            " WHERE conversation_id=? ORDER BY id", (conversation_id,))
        out = []
        for row in rows:
            item = json.loads(row["result_json"])
            item["message_id"] = row["id"]
            item["created_at"] = row["created_at"]
            out.append(item)
        return out

    # -- feedback + security ------------------------------------------------
    def set_feedback(self, user_id: int, message_id: int, rating: int) -> None:
        self._conn.execute(
            "INSERT INTO feedback(message_id,user_id,rating,created_at)"
            " VALUES(?,?,?,?) ON CONFLICT(message_id,user_id) DO UPDATE SET"
            " rating=excluded.rating, created_at=excluded.created_at",
            (message_id, user_id, 1 if rating > 0 else -1, _now()))
        self._conn.commit()

    def get_feedback(self, user_id: int, message_id: int) -> int | None:
        row = self._conn.execute(
            "SELECT rating FROM feedback WHERE user_id=? AND message_id=?",
            (user_id, message_id)).fetchone()
        return row["rating"] if row else None

    def list_feedback(self) -> list[dict]:
        return [dict(r) for r in self._conn.execute(
            "SELECT f.rating,f.created_at,u.username,m.question"
            " FROM feedback f JOIN users u ON u.id=f.user_id"
            " JOIN messages m ON m.id=f.message_id ORDER BY f.id DESC")]

    def record_security_events(self, user_id: int | None,
                               events: list[dict]) -> None:
        for event in events:
            self._conn.execute(
                "INSERT INTO security_events(user_id,event_json,created_at)"
                " VALUES(?,?,?)", (user_id, json.dumps(event, default=str),
                                    _now()))
        self._conn.commit()

    def list_security_events(self, limit: int = 100) -> list[dict]:
        out = []
        for row in self._conn.execute(
                "SELECT event_json,created_at FROM security_events"
                " ORDER BY id DESC LIMIT ?", (limit,)):
            event = json.loads(row["event_json"])
            event["recorded_at"] = row["created_at"]
            out.append(event)
        return out


    # -- ephemeral demo sessions -------------------------------------------
    def create_demo_session(self) -> dict:
        """Fresh isolated demo workspace per visitor (role 'demo').

        Each Try-Demo click creates a unique account with its own
        documents, index and chats, separate from registered users and
        from every other demo visitor.
        """
        self.purge_demo_sessions(max_age_hours=24)
        username = f"demo-{secrets.token_hex(4)}"
        user = self.create_user(username, secrets.token_urlsafe(24),
                                role="demo")
        return user

    def delete_user_cascade(self, user_id: int) -> None:
        convo_ids = [r[0] for r in self._conn.execute(
            "SELECT id FROM conversations WHERE user_id=?", (user_id,))]
        for cid in convo_ids:
            self._conn.execute(
                "DELETE FROM messages WHERE conversation_id=?", (cid,))
        for table in ("conversations", "documents", "feedback",
                      "password_resets"):
            self._conn.execute(
                f"DELETE FROM {table} WHERE user_id=?", (user_id,))
        self._conn.execute("DELETE FROM users WHERE id=?", (user_id,))
        self._conn.commit()

    def purge_demo_sessions(self, max_age_hours: float = 24) -> list[int]:
        """Delete demo accounts older than max_age; return their ids so
        the caller can remove their files/index directories."""
        from datetime import timedelta
        cutoff = (datetime.now(timezone.utc)
                  - timedelta(hours=max_age_hours)).isoformat(
                      timespec="seconds")
        ids = [r[0] for r in self._conn.execute(
            "SELECT id FROM users WHERE role='demo' AND created_at<?",
            (cutoff,))]
        for uid in ids:
            self.delete_user_cascade(uid)
        return ids

    # -- forgot password (admin-assisted; no email service) -----------------
    def request_password_reset(self, username: str) -> None:
        """Record a reset request. Publicly silent either way so account
        existence is not revealed; the one-time token is visible only in
        the admin dashboard, and the admin passes it to the user. No
        email is sent (this deployment has no mail service)."""
        user = self.get_user(username)
        if not user or user["role"] == "demo":
            return
        token = secrets.token_urlsafe(18)
        from datetime import timedelta
        expires = (datetime.now(timezone.utc)
                   + timedelta(hours=24)).isoformat(timespec="seconds")
        self._conn.execute(
            "INSERT INTO password_resets(user_id,token_hash,created_at,"
            "expires_at) VALUES(?,?,?,?)",
            (user["id"], hashlib.sha256(token.encode()).hexdigest()
             + "$" + token, _now(), expires))
        self._conn.commit()

    def list_password_resets(self) -> list[dict]:
        """Admin-only: pending reset tokens to hand to the user."""
        out = []
        for row in self._conn.execute(
                "SELECT p.id,u.username,p.token_hash,p.created_at,"
                "p.expires_at FROM password_resets p JOIN users u"
                " ON u.id=p.user_id WHERE p.used=0 ORDER BY p.id DESC"):
            item = dict(row)
            item["token"] = item.pop("token_hash").split("$", 1)[-1]
            out.append(item)
        return out

    def reset_password_with_token(self, username: str, token: str,
                                  new_password: str) -> bool:
        user = self.get_user(username)
        if not user or len(new_password) < 6:
            return False
        digest = hashlib.sha256(token.strip().encode()).hexdigest()
        row = self._conn.execute(
            "SELECT id,expires_at,token_hash FROM password_resets"
            " WHERE user_id=? AND used=0 ORDER BY id DESC",
            (user["id"],)).fetchone()
        if not row or row["expires_at"] < _now():
            return False
        if not hmac.compare_digest(row["token_hash"].split("$", 1)[0], digest):
            return False
        self._conn.execute(
            "UPDATE users SET password_hash=? WHERE id=?",
            (hash_password(new_password), user["id"]))
        self._conn.execute(
            "UPDATE password_resets SET used=1 WHERE id=?", (row["id"],))
        self._conn.commit()
        return True
