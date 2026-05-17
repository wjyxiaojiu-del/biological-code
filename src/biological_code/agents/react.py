"""ReAct (Reasoning + Acting) Agent implementation."""

import json
from typing import Any

from biological_code.models.deepseek import DeepSeekClient
from biological_code.tools.registry import get_registry
from biological_code.prompts.cache import PromptCache

# Token budget constants
MAX_TOOL_OUTPUT_TOKENS = 1500  # ~4 chars per token for mixed content
MAX_TOTAL_CONTEXT_TOKENS = 100000  # Leave headroom for 1M context window
CHARS_PER_TOKEN = 4  # Rough estimate


class ReActAgent:
    """ReAct agent: thinks, acts, observes, repeats."""

    def __init__(self, name: str = "react", max_steps: int = 10) -> None:
        self.name = name
        self.max_steps = max_steps
        self.llm = DeepSeekClient()
        self.tools = get_registry()
        self._prompt_cache = PromptCache()

    def _build_system_prompt(self, intent_hint: str | None = None) -> str:
        """Build the system prompt using PromptCache.

        Uses Jinja2 template when available, falls back to inline prompt.
        Caches compiled prompt by tools hash for reuse across calls.
        """
        # Choose template based on agent name
        template_map = {
            "experiment_design": "experiment.j2",
            "literature": "literature.j2",
        }
        template_name = template_map.get(self.name)

        extra_context = {}
        if intent_hint:
            extra_context["intent_hint"] = intent_hint

        # If we have a Jinja2 template, use PromptCache to compile it
        if template_name:
            try:
                return self._prompt_cache.compile(
                    template_name,
                    tools=self.tools.schemas,
                    extra_context=extra_context or None,
                )
            except Exception:
                pass  # Fall through to inline prompt

        # Inline fallback prompt
        tool_descriptions = []
        for tool_name in self.tools.list_tools():
            tool = self.tools.get(tool_name)
            tool_descriptions.append(f"- {tool.name}: {tool.description}")

        prompt = f"""You are an expert biological research assistant named Biological Code.
Your task is to help users with biological research through careful reasoning and tool use.

## Available Tools
{chr(10).join(tool_descriptions) if tool_descriptions else "(No tools available)"}

## Rules
1. Think step by step about what information you need.
2. When you need external data, use a tool call.
3. After receiving tool results, analyze and decide next step.
4. When you have enough information, provide the final answer.
5. Always cite PMIDs, UniProt IDs, or database sources.
6. If unsure, say so rather than hallucinate.

## Output Format
Thought: [your reasoning]
Action: [tool name or "final_answer"]
Input: [JSON parameters or your answer]
"""
        if intent_hint:
            prompt += f"\n## Context\nUser intent detected: {intent_hint}\n"

        return prompt

    def _truncate_tool_output(self, text: str) -> str:
        """Truncate tool output to stay within token budget.

        Preserves the beginning (most important info) and adds a note
        if truncation occurred.
        """
        max_chars = MAX_TOOL_OUTPUT_TOKENS * CHARS_PER_TOKEN
        if len(text) <= max_chars:
            return text
        return text[:max_chars] + f"\n... [truncated, {len(text) - max_chars} chars omitted]"

    def _estimate_tokens(self, messages: list[dict[str, Any]]) -> int:
        """Rough token count estimate for message list."""
        total_chars = 0
        for m in messages:
            total_chars += len(m.get("content", "") or "")
            # Account for tool_calls data (JSON arguments can be large)
            for tc in m.get("tool_calls", []):
                total_chars += len(tc.get("function", {}).get("arguments", ""))
                total_chars += len(tc.get("function", {}).get("name", ""))
        return total_chars // CHARS_PER_TOKEN

    def _trim_context_if_needed(self, messages: list[dict[str, str]]) -> list[dict[str, str]]:
        """Trim old tool/observation messages if context is too large.

        Keeps system prompt (first message) and recent messages,
        removes older middle messages (tool calls and observations).
        """
        if self._estimate_tokens(messages) < MAX_TOTAL_CONTEXT_TOKENS:
            return messages

        # Keep: system prompt (index 0), user query (index 1), and last 6 messages
        if len(messages) <= 8:
            return messages

        system = messages[0]
        user_query = messages[1]
        recent = messages[-6:]

        removed = len(messages) - 8
        trimmed = [system, user_query] + recent
        # Insert a note about what was removed
        trimmed.insert(2, {
            "role": "system",
            "content": f"[{removed} earlier messages trimmed to fit context window]",
        })
        return trimmed

    def _parse_action(self, text: str) -> tuple[str, dict[str, Any]] | None:
        """Parse ACTION and INPUT from LLM output (fallback mode).

        Case-insensitive: matches ACTION:, Action:, action:, etc.
        """
        action_match = None
        input_match = None

        for line in text.split("\n"):
            stripped = line.strip()
            upper = stripped.upper()
            if upper.startswith("ACTION:"):
                action_match = stripped.split(":", 1)[1].strip()
            elif upper.startswith("INPUT:"):
                input_match = stripped.split(":", 1)[1].strip()

        if not action_match:
            return None

        if action_match.lower() == "final_answer":
            return ("final_answer", {"answer": input_match or text})

        try:
            params = json.loads(input_match or "{}")
        except json.JSONDecodeError:
            params = {"query": input_match or ""}

        return (action_match, params)

    def run(self, user_query: str, intent_hint: str | None = None) -> str:
        """Execute the ReAct loop.

        Args:
            user_query: The user's natural language request.
            intent_hint: Optional intent classification hint.

        Returns:
            Final answer as a string.
        """
        # Check if LLM is available
        if not self.llm.is_available:
            return (
                "DeepSeek API key is not configured. The AI chat agent requires an API key.\n\n"
                "**What you can do without an API key:**\n"
                "- `bio search <query> --source pubmed` — Search PubMed\n"
                "- `bio search <query> --source uniprot` — Search UniProt\n"
                "- `bio search <query> --source kegg` — Search KEGG pathways\n"
                "- `bio pdf <file.pdf>` — Parse a PDF paper\n"
                "- Analyze DNA/RNA sequences via the Web UI\n\n"
                "**To enable AI chat:**\n"
                "Create a `.env` file with:\n"
                "```\n"
                "DEEPSEEK_API_KEY=sk-your-key-here\n"
                "```\n"
                "Get your key at: https://platform.deepseek.com"
            )

        system_prompt = self._build_system_prompt(intent_hint)
        messages: list[dict[str, str]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_query},
        ]

        observations: list[str] = []

        for step in range(self.max_steps):
            # Trim context if approaching limits
            messages = self._trim_context_if_needed(messages)

            # Call LLM with native tool calling
            response = self.llm.chat(
                messages=messages,
                tools=self.tools.schemas,
                temperature=0.2,
                max_tokens=2048,
            )

            message = response["choices"][0]["message"]
            content = message.get("content") or ""

            # Handle native tool calls (primary path for DeepSeek V4)
            if message.get("tool_calls"):
                assistant_msg: dict[str, Any] = {
                    "role": "assistant",
                    "content": content,
                    "tool_calls": message["tool_calls"],
                }
                messages.append(assistant_msg)

                for tool_call in message["tool_calls"]:
                    tool_name = tool_call["function"]["name"]
                    try:
                        args = json.loads(tool_call["function"]["arguments"])
                    except json.JSONDecodeError:
                        args = {}

                    try:
                        result = self.tools.execute(tool_name, args)
                        raw_output = json.dumps(result, ensure_ascii=False, default=str)
                        obs = f"Tool '{tool_name}' returned: {self._truncate_tool_output(raw_output)}"
                    except Exception as e:
                        obs = f"Tool '{tool_name}' failed: {e}"

                    observations.append(obs)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call["id"],
                        "content": obs,
                    })
                continue

            # No tool calls — try text-based ACTION/INPUT parsing first,
            # then fall back to treating content as final answer
            parsed = self._parse_action(content)
            if not parsed:
                if content:
                    return content
                # Empty content with no tool calls — prompt LLM to respond
                messages.append({"role": "user", "content": "Please provide your answer."})
                continue

            action_name, params = parsed
            if action_name == "final_answer":
                return params.get("answer", content)

            try:
                result = self.tools.execute(action_name, params)
                raw_obs = json.dumps(result, ensure_ascii=False, default=str)
                obs = f"Observation: {self._truncate_tool_output(raw_obs)}"
            except Exception as e:
                obs = f"Error: {e}"

            observations.append(obs)
            messages.append({"role": "assistant", "content": content})
            messages.append({"role": "user", "content": obs})

        # Max steps reached
        return (
            f"[Reached max steps ({self.max_steps})]\n\n"
            f"Latest observations:\n" + "\n".join(observations[-3:])
        )
