"""SessionMemory: simple combined working memory + SQLite persistence.

A lightweight session memory for horticultural research conversations.
Keeps an in-memory message list (working memory equivalent) and persists
conversation history to SQLite for long-term storage.

No ChromaDB, no embedding models. Just a clean session store.
"""

from __future__ import annotations

import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any


# Default path for the SQLite database
DEFAULT_DB_PATH = "./data/sessions.sqlite"
# Maximum number of recent context messages to return by default
DEFAULT_CONTEXT_LIMIT = 40


class SessionMemory:
    """Simple session memory with an in-memory message list + SQLite persistence.

    Use it like this:

        mem = SessionMemory()
        mem.add_user("What's the best pH for tomatoes?")
        mem.add_assistant("Tomatoes prefer pH 6.0-6.8 ...")
        messages = mem.get_context()  # returns list[dict] for LLM prompt
        mem.save_to_db()             # persist conversation to SQLite

        # Later, restore:
        messages = mem.load_from_db(session_id)
    """

    def __init__(
        self,
        session_id: str | None = None,
        db_path: str = DEFAULT_DB_PATH,
        max_messages: int = DEFAULT_CONTEXT_LIMIT,
    ) -> None:
        self.session_id = session_id or f"session-{uuid.uuid4().hex[:8]}"
        self.db_path = db_path
        self.max_messages = max_messages
        # In-memory message list — the "working memory"
        self.messages: list[dict[str, str]] = []

        # Ensure the DB directory exists
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    # ── Database helpers ────────────────────────────────────────────────────

    def _get_conn(self) -> sqlite3.Connection:
        """Get a SQLite connection with tables created."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT UNIQUE NOT NULL,
                started_at REAL NOT NULL,
                ended_at REAL,
                summary TEXT
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp REAL NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(session_id)
            );
            CREATE INDEX IF NOT EXISTS idx_msg_session
                ON messages(session_id);
        """)
        conn.commit()
        return conn

    # ── In-memory operations (working memory equivalent) ────────────────────

    def add_user(self, msg: str) -> None:
        """Add a user message to the in-memory list."""
        self.messages.append({"role": "user", "content": msg})
        self._trim()

    def add_assistant(self, msg: str) -> None:
        """Add an assistant message to the in-memory list."""
        self.messages.append({"role": "assistant", "content": msg})
        self._trim()

    def add_system(self, msg: str) -> None:
        """Add a system message (e.g., tool output, context note)."""
        self.messages.append({"role": "system", "content": msg})
        self._trim()

    def get_context(self, limit: int | None = None) -> list[dict[str, str]]:
        """Return recent conversation context as a list of message dicts.

        Args:
            limit: Max messages to return. Defaults to self.max_messages.
        """
        limit = limit or self.max_messages
        return self.messages[-limit:]

    def clear(self) -> None:
        """Clear the in-memory message list (keeps DB session)."""
        self.messages.clear()

    @property
    def turn_count(self) -> int:
        """Number of user-assistant pairs (turns)."""
        user_msgs = sum(1 for m in self.messages if m["role"] == "user")
        return user_msgs

    def _trim(self) -> None:
        """Drop oldest messages if we exceed max_messages."""
        while len(self.messages) > self.max_messages:
            self.messages.pop(0)

    # ── SQLite persistence ──────────────────────────────────────────────────

    def save_to_db(self, summary: str = "") -> None:
        """Persist all in-memory messages to the SQLite database.

        Saves the session record and all messages. Safe to call multiple
        times – updates existing records.

        Args:
            summary: Optional conversation summary to store with the session.
        """
        conn = self._get_conn()
        try:
            now = time.time()
            # Upsert session record
            conn.execute(
                """INSERT INTO sessions (session_id, started_at, ended_at, summary)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(session_id) DO UPDATE SET
                       ended_at = excluded.ended_at,
                       summary = CASE WHEN excluded.summary != ''
                                      THEN excluded.summary
                                      ELSE summary END""",
                (self.session_id, now, now, summary),
            )
            # Delete old messages for this session, then re-insert
            conn.execute(
                "DELETE FROM messages WHERE session_id = ?",
                (self.session_id,),
            )
            for msg in self.messages:
                conn.execute(
                    "INSERT INTO messages (session_id, role, content, timestamp) "
                    "VALUES (?, ?, ?, ?)",
                    (self.session_id, msg["role"], msg["content"], now),
                )
            conn.commit()
        finally:
            conn.close()

    def load_from_db(self, session_id: str) -> list[dict[str, str]]:
        """Load messages for a session from SQLite and populate in-memory list.

        Returns the loaded message list (also stored in self.messages).

        Args:
            session_id: The session ID to load.
        """
        self.session_id = session_id
        conn = self._get_conn()
        try:
            rows = conn.execute(
                "SELECT role, content FROM messages "
                "WHERE session_id = ? ORDER BY id ASC",
                (session_id,),
            ).fetchall()
            self.messages = [
                {"role": row["role"], "content": row["content"]}
                for row in rows
            ]
            return list(self.messages)
        finally:
            conn.close()

    def list_sessions(self, limit: int = 20) -> list[dict[str, Any]]:
        """Return recent sessions from the database."""
        conn = self._get_conn()
        try:
            rows = conn.execute(
                "SELECT session_id, started_at, ended_at, summary "
                "FROM sessions ORDER BY started_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def delete_session(self, session_id: str) -> None:
        """Remove a session and its messages from the database."""
        conn = self._get_conn()
        try:
            conn.execute(
                "DELETE FROM messages WHERE session_id = ?", (session_id,)
            )
            conn.execute(
                "DELETE FROM sessions WHERE session_id = ?", (session_id,)
            )
            conn.commit()
        finally:
            conn.close()

    # ── Convenience ─────────────────────────────────────────────────────────

    def close(self) -> None:
        """Placeholder for API compatibility. Does nothing (no persistent
        connections to clean up — each save/load opens and closes its own)."""
        pass
