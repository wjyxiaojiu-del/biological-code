"""Episodic memory: session history stored in SQLite."""

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from biological_code.config import get_settings
from biological_code.exceptions import MemoryError


class EpisodicMemory:
    """Stores conversation history across sessions using SQLite.

    Enables the agent to recall previous research sessions,
    including queries, tool calls, and final answers.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        db_path = Path(self.settings.session_db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            self._conn = sqlite3.connect(str(db_path))
            self._conn.row_factory = sqlite3.Row
            self._init_db()
        except sqlite3.Error as e:
            raise MemoryError(f"Failed to initialize episodic memory: {e}") from e

    def _init_db(self) -> None:
        """Create tables if they don't exist."""
        self._conn.executescript("""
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
                tool_name TEXT,
                timestamp REAL NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(session_id)
            );

            CREATE INDEX IF NOT EXISTS idx_messages_session
                ON messages(session_id);
            CREATE INDEX IF NOT EXISTS idx_messages_timestamp
                ON messages(timestamp);
        """)
        self._conn.commit()

    def create_session(self, session_id: str) -> None:
        """Start a new session."""
        try:
            self._conn.execute(
                "INSERT OR IGNORE INTO sessions (session_id, started_at) VALUES (?, ?)",
                (session_id, time.time()),
            )
            self._conn.commit()
        except sqlite3.Error as e:
            raise MemoryError(f"Failed to create session: {e}") from e

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tool_name: str | None = None,
    ) -> None:
        """Record a message in the current session.

        Args:
            session_id: The session identifier.
            role: Message role ('user', 'assistant', 'tool', 'system').
            content: Message content.
            tool_name: Optional tool name if this is a tool result.
        """
        try:
            self._conn.execute(
                "INSERT INTO messages (session_id, role, content, tool_name, timestamp) "
                "VALUES (?, ?, ?, ?, ?)",
                (session_id, role, content, tool_name, time.time()),
            )
            self._conn.commit()
        except sqlite3.Error as e:
            raise MemoryError(f"Failed to add message: {e}") from e

    def end_session(self, session_id: str, summary: str = "") -> None:
        """Close a session with an optional summary."""
        try:
            self._conn.execute(
                "UPDATE sessions SET ended_at = ?, summary = ? WHERE session_id = ?",
                (time.time(), summary, session_id),
            )
            self._conn.commit()
        except sqlite3.Error as e:
            raise MemoryError(f"Failed to end session: {e}") from e

    def get_session_messages(
        self, session_id: str, limit: int = 50
    ) -> list[dict[str, Any]]:
        """Retrieve messages from a specific session."""
        try:
            cursor = self._conn.execute(
                "SELECT role, content, tool_name, timestamp "
                "FROM messages WHERE session_id = ? "
                "ORDER BY timestamp ASC LIMIT ?",
                (session_id, limit),
            )
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            raise MemoryError(f"Failed to retrieve messages: {e}") from e

    def get_recent_sessions(self, limit: int = 10) -> list[dict[str, Any]]:
        """Get recent sessions with summaries."""
        try:
            cursor = self._conn.execute(
                "SELECT session_id, started_at, ended_at, summary "
                "FROM sessions ORDER BY started_at DESC LIMIT ?",
                (limit,),
            )
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            raise MemoryError(f"Failed to retrieve sessions: {e}") from e

    def search_messages(
        self, query: str, limit: int = 10
    ) -> list[dict[str, Any]]:
        """Full-text search across all stored messages."""
        try:
            cursor = self._conn.execute(
                "SELECT session_id, role, content, tool_name, timestamp "
                "FROM messages WHERE content LIKE ? "
                "ORDER BY timestamp DESC LIMIT ?",
                (f"%{query}%", limit),
            )
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            raise MemoryError(f"Failed to search messages: {e}") from e

    def get_message_count(self, session_id: str | None = None) -> int:
        """Count messages, optionally filtered by session."""
        try:
            if session_id:
                cursor = self._conn.execute(
                    "SELECT COUNT(*) FROM messages WHERE session_id = ?",
                    (session_id,),
                )
            else:
                cursor = self._conn.execute("SELECT COUNT(*) FROM messages")
            return cursor.fetchone()[0]
        except sqlite3.Error as e:
            raise MemoryError(f"Failed to count messages: {e}") from e

    def close(self) -> None:
        """Close the database connection."""
        self._conn.close()

    def __del__(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass
