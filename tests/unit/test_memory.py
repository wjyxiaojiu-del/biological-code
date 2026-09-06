"""Unit tests for memory systems."""

import pytest

from biological_code.memory.working import WorkingMemory


class TestWorkingMemory:
    """Tests for WorkingMemory."""

    def test_add_and_get_context(self) -> None:
        mem = WorkingMemory(max_turns=5)
        mem.add_user_message("hello")
        mem.add_assistant_message("hi there")

        ctx = mem.get_context()
        assert len(ctx) == 2
        assert ctx[0]["role"] == "user"
        assert ctx[0]["content"] == "hello"
        assert ctx[1]["role"] == "assistant"

    def test_sliding_window(self) -> None:
        mem = WorkingMemory(max_turns=2)
        for i in range(10):
            mem.add_user_message(f"msg {i}")
            mem.add_assistant_message(f"reply {i}")

        ctx = mem.get_context()
        assert len(ctx) <= 4  # max_turns * 2

    def test_metadata(self) -> None:
        mem = WorkingMemory()
        mem.set_context("organism", "human")
        mem.set_context("gene", "TP53")

        assert mem.get_context_value("organism") == "human"
        assert mem.get_context_value("gene") == "TP53"
        assert mem.get_context_value("missing", "default") == "default"

    def test_clear(self) -> None:
        mem = WorkingMemory()
        mem.add_user_message("test")
        mem.set_context("key", "value")

        mem.clear()
        assert mem.get_context() == []
        assert mem.get_context_value("key") is None

    def test_turn_count(self) -> None:
        mem = WorkingMemory()
        assert mem.turn_count == 0

        mem.add_user_message("q1")
        mem.add_assistant_message("a1")
        assert mem.turn_count == 1

        mem.add_user_message("q2")
        mem.add_assistant_message("a2")
        assert mem.turn_count == 2

    def test_system_message(self) -> None:
        mem = WorkingMemory()
        mem.add_system_message("tool result")
        ctx = mem.get_context()
        assert ctx[0]["role"] == "system"


class TestEpisodicMemory:
    """Tests for EpisodicMemory (SQLite-backed)."""

    @pytest.fixture
    def episodic(self, tmp_path):
        """Create a temp episodic memory for testing."""
        import os

        from biological_code.config import get_settings

        os.environ["SESSION_DB_PATH"] = str(tmp_path / "test_sessions.sqlite")
        # Clear cached settings so it picks up the new env var
        get_settings.cache_clear()

        from biological_code.memory.episodic import EpisodicMemory
        mem = EpisodicMemory()
        yield mem
        mem.close()
        # Clean up env
        os.environ.pop("SESSION_DB_PATH", None)
        get_settings.cache_clear()

    def test_create_session(self, episodic) -> None:
        episodic.create_session("test-session-1")
        sessions = episodic.get_recent_sessions()
        assert len(sessions) == 1
        assert sessions[0]["session_id"] == "test-session-1"

    def test_add_and_get_messages(self, episodic) -> None:
        episodic.create_session("s1")
        episodic.add_message("s1", "user", "What is CRISPR?")
        episodic.add_message("s1", "assistant", "CRISPR is...")
        episodic.add_message("s1", "tool", '{"result": "ok"}', tool_name="search_pubmed")

        msgs = episodic.get_session_messages("s1")
        assert len(msgs) == 3
        assert msgs[0]["role"] == "user"
        assert msgs[2]["tool_name"] == "search_pubmed"

    def test_search_messages(self, episodic) -> None:
        episodic.create_session("s2")
        episodic.add_message("s2", "user", "Tell me about p53 protein")
        episodic.add_message("s2", "assistant", "p53 is a tumor suppressor")

        results = episodic.search_messages("p53")
        assert len(results) >= 2

    def test_end_session_with_summary(self, episodic) -> None:
        episodic.create_session("s3")
        episodic.end_session("s3", summary="Discussed CRISPR experiments")

        sessions = episodic.get_recent_sessions()
        s3 = next(s for s in sessions if s["session_id"] == "s3")
        assert s3["summary"] == "Discussed CRISPR experiments"

    def test_message_count(self, episodic) -> None:
        episodic.create_session("s4")
        episodic.add_message("s4", "user", "a")
        episodic.add_message("s4", "assistant", "b")

        assert episodic.get_message_count("s4") == 2
        assert episodic.get_message_count() >= 2
