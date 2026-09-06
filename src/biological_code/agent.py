"""Unified ReAct Agent for Horticulture Code.

Thought → Action → Observation loop with tool calling and structured output.
Now simplified — no multi-agent dispatch, no PromptCache overhead.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Any

from biological_code.models.deepseek import get_deepseek_client
from biological_code.tools.registry import get_registry

# ─── System Prompt ────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are a horticultural research AI assistant specializing in vegetables, fruits, and flowers.

Your capabilities:
1. Literature search — find and summarize scientific papers
2. Sequence analysis — analyze DNA/RNA/protein sequences
3. Experiment design — help design research protocols
4. Document parsing — extract structured info from PDF papers

When answering:
- Cite sources (PMID, DOI) when using literature search results
- Be precise about gene names, species, and experimental conditions
- Acknowledge limitations honestly — don't fabricate data
- Respond in the same language as the user's query

Available tools are provided as function schemas. Use them when needed.
"""

# ─── Constants ────────────────────────────────────────────────────────────────

MAX_STEPS = 15
MAX_EXECUTION_TIME_S = 180
MAX_SAME_TOOL_FAILURES = 3

@dataclass
class AgentResult:
    """Structured agent response."""
    answer: str
    citations: list[str] = field(default_factory=list)
    tools_used: list[str] = field(default_factory=list)
    tool_call_count: int = 0
    confidence: float = 0.0
    intent: str = "general"

    def to_dict(self) -> dict[str, Any]:
        return {
            "answer": self.answer,
            "citations": self.citations,
            "tools_used": self.tools_used,
            "tool_call_count": self.tool_call_count,
            "confidence": self.confidence,
            "intent": self.intent,
        }


class Agent:
    """ReAct Agent for horticultural research tasks."""

    def __init__(self, name: str = "hort-agent", max_steps: int = MAX_STEPS) -> None:
        self.name = name
        self.max_steps = max_steps
        self.llm = get_deepseek_client()
        self.tools = get_registry()

    def _build_system_prompt(self, agent_category: str | None = None) -> str:
        """Build system prompt with available tool descriptions."""
        schemas = self.tools.schemas
        if agent_category:
            schemas = self.tools.schemas

        tool_descs = []
        for s in schemas:
            name = s["function"]["name"]
            desc = s["function"].get("description", "")
            tool_descs.append(f"- {name}: {desc}")

        tools_section = "\n".join(tool_descs) if tool_descs else "No tools available."
        return SYSTEM_PROMPT + f"\n\n## Available Tools\n\n{tools_section}"

    def _count_tokens_approx(self, text: str) -> int:
        """Approximate token count (4 chars ≈ 1 token for mixed CN/EN)."""
        return len(text) // 2

    def _trim_tool_output(self, output: str, max_tokens: int = 3000) -> str:
        """Trim tool output to fit token budget."""
        if self._count_tokens_approx(output) <= max_tokens:
            return output
        return output[:max_tokens * 2] + "\n... (truncated)"

    def _should_stop(self, text: str) -> bool:
        """Check if agent signals task completion."""
        patterns = [
            r"FINAL ANSWER:",
            r"最终答案[：:]",
            r"任务完成",
            r"Task complete",
        ]
        return any(re.search(p, text) for p in patterns)

    def run(
        self,
        query: str,
        intent=None,
        history: list[dict[str, str]] | None = None,
    ) -> AgentResult:
        """Execute the ReAct loop and return structured result.

        Args:
            query: User's natural language query
            intent: Pre-classified intent (IntentResult or str)
            history: Previous conversation turns

        Returns:
            AgentResult with answer, citations, tool usage stats
        """
        intent_str = getattr(intent, "intent", None) or str(intent) if intent else "general"

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self._build_system_prompt(intent_str)},
        ]

        # Add conversation history (max last 10 turns)
        if history:
            messages.extend(history[-20:])

        messages.append({"role": "user", "content": query})

        # Track execution state
        tools_used: list[str] = []
        citations: list[str] = []
        observations: list[str] = []
        same_tool_fail_count: dict[str, int] = {}
        start_time = time.time()

        for step in range(self.max_steps):
            # Time check
            if time.time() - start_time > MAX_EXECUTION_TIME_S:
                observations.append("Execution time limit reached.")
                break

            try:
                response = self.llm.chat(messages=messages, tools=self.tools.schemas)
            except Exception as e:
                messages.append({"role": "system", "content": f"Error: {e}. Please retry."})
                continue

            msg = response.choices[0].message

            # Case 1: Plain text reply (no tool calls) → done
            if msg.content and not msg.tool_calls:
                # Extract citations from final text
                for pattern in [r'PMID[:\s]*(\d+)', r'DOI[:\s]*([^\s,]+)']:
                    citations.extend(re.findall(pattern, msg.content))
                result = AgentResult(
                    answer=msg.content,
                    citations=list(dict.fromkeys(citations)),  # deduplicate
                    tools_used=list(dict.fromkeys(tools_used)),
                    tool_call_count=len(tools_used),
                    confidence=min(0.5 + len(tools_used) * 0.1, 0.95),
                    intent=intent_str,
                )
                return result

            # Case 2: Tool calls
            if msg.tool_calls:
                for tc in msg.tool_calls:
                    tool_name = tc.function.name
                    try:
                        tool_args = json.loads(tc.function.arguments)
                    except json.JSONDecodeError:
                        tool_args = {}

                    tools_used.append(tool_name)
                    messages.append({
                        "role": "assistant",
                        "content": msg.content or "",
                        "tool_calls": [tc],
                    })

                    # Check duplicate/same-failure limits
                    failure_count = same_tool_fail_count.get(tool_name, 0)
                    if failure_count >= MAX_SAME_TOOL_FAILURES:
                        tool_result = f"Tool '{tool_name}' failed {failure_count} times. Try a different approach."
                    else:
                        try:
                            raw = self.tools.call(tool_name, **tool_args)
                            tool_result = self._trim_tool_output(str(raw))
                            same_tool_fail_count.pop(tool_name, None)  # Reset on success
                        except Exception as e:
                            same_tool_fail_count[tool_name] = failure_count + 1
                            tool_result = f"Error: {e}"

                    observations.append(f"[{tool_name}] {tool_result[:200]}...")

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": tool_result,
                    })

                # Check if we found citations
                for tc in msg.tool_calls:
                    if tc.function.name in ("search_pubmed", "fetch_pubmed_abstract"):
                        try:
                            args = json.loads(tc.function.arguments)
                            if "pmid" in args:
                                citations.append(args["pmid"])
                        except (json.JSONDecodeError, KeyError):
                            pass

                continue

        # Max steps reached — craft summary
        # Use last 3 observations as context for a final summary
        recent = observations[-3:] if observations else []
        summary_context = "\n".join(recent) if recent else "No specific data collected."
        prompt = f"Summarize findings based on these observations:\n{summary_context}\n\nQuery: {query}"

        try:
            response = self.llm.chat(messages=[
                {"role": "system", "content": "You are a horticultural research assistant. Provide a concise summary."},
                {"role": "user", "content": prompt},
            ])
            answer = response.choices[0].message.content or "Unable to generate summary."
        except Exception:
            answer = "Analysis incomplete. Please try with a more specific query."

        return AgentResult(
            answer=answer,
            citations=list(dict.fromkeys(citations)),
            tools_used=list(dict.fromkeys(tools_used)),
            tool_call_count=len(tools_used),
            confidence=0.4,
            intent=intent_str,
        )


# ─── Convenience functions ───────────────────────────────────────────────────


_agent: Agent | None = None


def get_agent() -> Agent:
    """Get or create the global agent instance."""
    global _agent
    if _agent is None:
        _agent = Agent()
    return _agent


def run_agent(
    query: str,
    intent=None,
    history: list[dict[str, str]] | None = None,
) -> AgentResult:
    """Run the agent on a query and return structured results."""
    return get_agent().run(query, intent=intent, history=history)
