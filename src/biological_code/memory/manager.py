"""Memory Manager: unifies Working, Episodic, and Semantic memory.

Provides cross-memory retrieval and automatic conversation summarization.
"""

import uuid
from typing import Any

from biological_code.memory.working import WorkingMemory
from biological_code.memory.episodic import EpisodicMemory
from biological_code.memory.semantic import SemanticMemory
from biological_code.models.deepseek import get_deepseek_client
from biological_code.exceptions import MemoryError

# Auto-summarize threshold: summarize after this many turns
AUTO_SUMMARIZE_THRESHOLD = 15


class MemoryManager:
    """Unified memory manager across three memory tiers.

    Coordinates WorkingMemory (session), EpisodicMemory (history),
    and SemanticMemory (knowledge) for coherent context retrieval.
    """

    def __init__(self, session_id: str | None = None) -> None:
        self.session_id = session_id or f"session-{uuid.uuid4().hex[:8]}"
        self.working = WorkingMemory(max_turns=20)
        self.episodic = EpisodicMemory()
        self._llm = get_deepseek_client()

        # Lazy-init semantic memory (heavy: loads embedding model)
        self._semantic: SemanticMemory | None = None

        # Register session
        self.episodic.create_session(self.session_id)

    @property
    def semantic(self) -> SemanticMemory:
        """Lazy-load semantic memory (triggers model download on first use)."""
        if self._semantic is None:
            self._semantic = SemanticMemory()
        return self._semantic

    # ── Conversation Recording ──

    def record_user(self, content: str) -> None:
        """Record a user message in working + episodic memory."""
        self.working.add_user_message(content)
        self.episodic.add_message(self.session_id, "user", content)

    def record_assistant(self, content: str) -> None:
        """Record an assistant response in working + episodic memory."""
        self.working.add_assistant_message(content)
        self.episodic.add_message(self.session_id, "assistant", content)

    def record_tool(self, tool_name: str, result: str) -> None:
        """Record a tool call result in working + episodic memory."""
        self.working.add_system_message(f"[{tool_name}] {result}")
        self.episodic.add_message(
            self.session_id, "tool", result, tool_name=tool_name
        )

    # ── Context Retrieval ──

    def get_context_messages(self) -> list[dict[str, str]]:
        """Get working memory context for the LLM."""
        return self.working.get_context()

    def recall_similar(self, query: str, n_results: int = 3) -> list[dict[str, Any]]:
        """Search semantic memory for papers/knowledge related to query.

        Returns empty list if semantic memory is not initialized
        (e.g., ChromaDB not installed or no papers indexed).
        """
        try:
            return self.semantic.search(query, n_results=n_results)
        except Exception:
            return []

    def recall_previous_sessions(
        self, query: str, limit: int = 5
    ) -> list[dict[str, Any]]:
        """Search episodic memory for relevant past conversations."""
        return self.episodic.search_messages(query, limit=limit)

    def cross_memory_search(self, query: str) -> dict[str, Any]:
        """Search across all memory tiers for a unified context.

        Returns:
            Dict with 'working', 'episodic', and 'semantic' results.
        """
        return {
            "working": self.working.get_context()[-4:],  # Last 2 turns
            "episodic": self.recall_previous_sessions(query, limit=3),
            "semantic": self.recall_similar(query, n_results=3),
        }

    # ── Paper Indexing ──

    def index_paper(
        self,
        title: str,
        abstract: str,
        pmid: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Add a paper to semantic memory for future retrieval.

        Returns the document ID.
        """
        return self.semantic.add_paper(title, abstract, pmid, metadata)

    # ── Auto-Summarization ──

    def should_summarize(self) -> bool:
        """Check if the conversation is long enough to warrant summarization."""
        return self.working.turn_count >= AUTO_SUMMARIZE_THRESHOLD

    def auto_summarize_if_needed(self) -> str | None:
        """Summarize conversation and store in episodic memory if threshold met.

        Returns the summary text, or None if summarization was not triggered.
        """
        if not self.should_summarize():
            return None

        summary = self._generate_summary()
        if summary:
            self.episodic.end_session(self.session_id, summary=summary)
            # Start a new session for continued conversation
            self.session_id = f"session-{uuid.uuid4().hex[:8]}"
            self.episodic.create_session(self.session_id)
            # Keep working memory but trim it
            self.working.messages.clear()
            self.working.add_system_message(
                f"[Previous session summary] {summary}"
            )

        return summary

    def _generate_summary(self) -> str:
        """Use LLM to generate a concise summary of the conversation."""
        if not self._llm.is_available:
            return ""

        messages = self.working.get_context()
        if not messages:
            return ""

        # Build summarization prompt
        conversation_text = "\n".join(
            f"{m['role']}: {m['content'][:500]}" for m in messages
        )

        summary_prompt = [
            {
                "role": "system",
                "content": (
                    "Summarize the following biological research conversation in 3-5 sentences. "
                    "Focus on: 1) What topics were discussed, 2) What conclusions were reached, "
                    "3) What questions remain open. Be concise and factual."
                ),
            },
            {
                "role": "user",
                "content": conversation_text[:4000],
            },
        ]

        try:
            response = self._llm.quick_chat(summary_prompt, max_tokens=300)
            return response
        except Exception:
            return ""

    # ── Session Lifecycle ──

    def end_session(self, summary: str = "") -> None:
        """End the current session and persist to episodic memory."""
        if not summary and self.working.turn_count > 0:
            summary = self._generate_summary()
        self.episodic.end_session(self.session_id, summary=summary)
        self.working.clear()

    def close(self) -> None:
        """Release resources (SQLite connections, etc.)."""
        self.episodic.close()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    def get_session_stats(self) -> dict[str, Any]:
        """Return stats about the current session and memory usage."""
        return {
            "session_id": self.session_id,
            "turn_count": self.working.turn_count,
            "total_messages": self.episodic.get_message_count(),
            "recent_sessions": len(self.episodic.get_recent_sessions(5)),
        }
