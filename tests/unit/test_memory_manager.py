"""Unit tests for MemoryManager."""

import pytest

from biological_code.memory.manager import MemoryManager


class TestMemoryManager:
    """Tests for MemoryManager (without heavy dependencies)."""

    @pytest.fixture
    def mm(self, tmp_path, monkeypatch):
        """Create a MemoryManager with temp DB."""
        import os
        monkeypatch.setenv("SESSION_DB_PATH", str(tmp_path / "test.sqlite"))
        monkeypatch.setenv("CHROMA_DB_PATH", str(tmp_path / "chroma"))
        manager = MemoryManager(session_id="test-session")
        yield manager
        manager.episodic.close()
        os.environ.pop("SESSION_DB_PATH", None)
        os.environ.pop("CHROMA_DB_PATH", None)

    def test_session_created(self, mm) -> None:
        assert mm.session_id == "test-session"
        sessions = mm.episodic.get_recent_sessions()
        assert any(s["session_id"] == "test-session" for s in sessions)

    def test_record_messages(self, mm) -> None:
        mm.record_user("What is CRISPR?")
        mm.record_assistant("CRISPR is a gene editing tool.")

        ctx = mm.get_context_messages()
        assert len(ctx) == 2
        assert ctx[0]["role"] == "user"
        assert ctx[1]["role"] == "assistant"

        # Also in episodic
        msgs = mm.episodic.get_session_messages("test-session")
        assert len(msgs) == 2

    def test_record_tool(self, mm) -> None:
        mm.record_tool("search_pubmed", '{"pmid": "12345"}')

        ctx = mm.get_context_messages()
        assert any("search_pubmed" in m["content"] for m in ctx)

    def test_cross_memory_search(self, mm) -> None:
        mm.record_user("Tell me about p53")
        mm.record_assistant("p53 is a tumor suppressor protein.")

        results = mm.cross_memory_search("p53")
        assert "working" in results
        assert "episodic" in results
        assert "semantic" in results

    def test_should_summarize(self, mm) -> None:
        assert mm.should_summarize() is False

        # Add enough turns to trigger
        for i in range(16):
            mm.record_user(f"question {i}")
            mm.record_assistant(f"answer {i}")

        assert mm.should_summarize() is True

    def test_session_stats(self, mm) -> None:
        mm.record_user("hello")
        mm.record_assistant("hi")

        stats = mm.get_session_stats()
        assert stats["session_id"] == "test-session"
        assert stats["turn_count"] == 1
