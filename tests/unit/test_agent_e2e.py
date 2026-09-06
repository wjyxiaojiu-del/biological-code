"""End-to-end tests for the Agent pipeline.

Tests the full flow: user query → router → agent → tool call → final answer.
Uses mocked LLM responses to avoid API calls.
"""

import json
from unittest.mock import PropertyMock, patch

from biological_code.agents.experiment import ExperimentAgent
from biological_code.agents.literature import LiteratureAgent
from biological_code.agents.react import ReActAgent
from biological_code.agents.router import IntentRouter


def _make_agent(name: str = "general", max_steps: int = 3) -> ReActAgent:
    """Create an agent with mocked is_available."""
    agent = ReActAgent(name=name, max_steps=max_steps)
    # Force is_available to return True for testing
    type(agent.llm).is_available = PropertyMock(return_value=True)
    return agent


class TestAgentE2E:
    """End-to-end agent pipeline tests."""

    def test_router_classifies_and_routes(self) -> None:
        """Test that router correctly classifies intent and selects agent."""
        router = IntentRouter()

        # Experiment intent
        agent, intent, _ = router.route("设计一个CRISPR敲除实验")
        assert isinstance(agent, ExperimentAgent)
        assert intent == "experiment_design"

        # Literature intent
        agent, intent, _ = router.route("帮我找几篇关于ferroptosis的文献")
        assert isinstance(agent, LiteratureAgent)
        assert intent == "literature_review"

        # General intent (low confidence)
        agent, intent, _ = router.route("hello world")
        assert isinstance(agent, ReActAgent)
        assert intent == "general"

    @patch("biological_code.models.deepseek.DeepSeekClient.chat")
    def test_react_agent_tool_call_flow(self, mock_chat) -> None:
        """Test ReAct agent with native tool calling."""
        agent = _make_agent(max_steps=3)

        # First call: LLM returns a tool call
        tool_call_id = "call_123"
        mock_chat.side_effect = [
            # Step 1: tool call
            {
                "choices": [{
                    "message": {
                        "content": "",
                        "tool_calls": [{
                            "id": tool_call_id,
                            "function": {
                                "name": "search_pubmed",
                                "arguments": json.dumps({"query": "CRISPR", "max_results": 3}),
                            },
                        }],
                    },
                }],
            },
            # Step 2: final answer
            {
                "choices": [{
                    "message": {
                        "content": "Based on the search results, CRISPR is a gene editing tool...",
                        "tool_calls": None,
                    },
                }],
            },
        ]

        with patch.object(agent.tools, "execute", return_value={"articles": [{"pmid": "123"}]}):
            result = agent.run("Tell me about CRISPR")

        assert "CRISPR" in result
        assert mock_chat.call_count == 2

    @patch("biological_code.models.deepseek.DeepSeekClient.chat")
    def test_react_agent_direct_answer(self, mock_chat) -> None:
        """Test ReAct agent when LLM gives direct answer (no tool call)."""
        agent = _make_agent(max_steps=3)

        mock_chat.return_value = {
            "choices": [{
                "message": {
                    "content": "DNA is deoxyribonucleic acid.",
                    "tool_calls": None,
                },
            }],
        }

        result = agent.run("What is DNA?")
        assert "DNA" in result
        assert mock_chat.call_count == 1

    @patch("biological_code.models.deepseek.DeepSeekClient.chat")
    def test_react_agent_max_steps(self, mock_chat) -> None:
        """Test agent stops at max steps."""
        agent = _make_agent(max_steps=2)

        # Always return tool calls (never gives final answer)
        mock_chat.return_value = {
            "choices": [{
                "message": {
                    "content": "",
                    "tool_calls": [{
                        "id": "call_1",
                        "function": {
                            "name": "search_pubmed",
                            "arguments": json.dumps({"query": "test"}),
                        },
                    }],
                },
            }],
        }

        with patch.object(agent.tools, "execute", return_value={"articles": []}):
            result = agent.run("infinite loop test")

        assert "max steps" in result.lower()

    @patch("biological_code.models.deepseek.DeepSeekClient.chat")
    def test_react_agent_fallback_parsing(self, mock_chat) -> None:
        """Test agent's text-based ACTION/INPUT fallback."""
        agent = _make_agent(max_steps=3)

        mock_chat.side_effect = [
            # Step 1: text-based action
            {
                "choices": [{
                    "message": {
                        "content": "Thought: I need to search\nAction: search_pubmed\nInput: {\"query\": \"p53\"}",
                        "tool_calls": None,
                    },
                }],
            },
            # Step 2: final answer
            {
                "choices": [{
                    "message": {
                        "content": "p53 is a tumor suppressor protein.",
                        "tool_calls": None,
                    },
                }],
            },
        ]

        with patch.object(agent.tools, "execute", return_value={"articles": []}):
            result = agent.run("What is p53?")

        assert "p53" in result.lower()

    @patch("biological_code.models.deepseek.DeepSeekClient.chat")
    def test_experiment_agent_uses_template(self, mock_chat) -> None:
        """Test that ExperimentAgent uses the experiment template."""
        agent = ExperimentAgent()
        type(agent.llm).is_available = PropertyMock(return_value=True)

        mock_chat.return_value = {
            "choices": [{
                "message": {
                    "content": "Here is your CRISPR experiment protocol...",
                    "tool_calls": None,
                },
            }],
        }

        agent.run("Design a CRISPR knockout experiment for TP53")

        # Verify the system prompt was built (may use template or fallback)
        assert mock_chat.called
        call_args = mock_chat.call_args
        messages = call_args.kwargs.get("messages", call_args[1].get("messages", []))
        system_msg = messages[0]["content"]
        # Should contain safety-related content
        assert "safety" in system_msg.lower() or "controls" in system_msg.lower()

    @patch("biological_code.models.deepseek.DeepSeekClient.chat")
    def test_literature_agent_citation_rules(self, mock_chat) -> None:
        """Test that LiteratureAgent includes citation rules."""
        agent = LiteratureAgent()
        type(agent.llm).is_available = PropertyMock(return_value=True)

        mock_chat.return_value = {
            "choices": [{
                "message": {
                    "content": "Based on the literature review...",
                    "tool_calls": None,
                },
            }],
        }

        agent.run("Summarize recent papers on ferroptosis")

        call_args = mock_chat.call_args
        messages = call_args.kwargs.get("messages", call_args[1].get("messages", []))
        system_msg = messages[0]["content"]
        assert "pmid" in system_msg.lower() or "cite" in system_msg.lower()

    def test_router_with_memory_context(self) -> None:
        """Test that router passes memory context to agent."""
        router = IntentRouter()

        with patch.object(ReActAgent, "run", return_value="response") as mock_run:
            router.run("What is CRISPR?", memory_context="Previous: discussed p53")

        mock_run.assert_called_once()
        call_args = mock_run.call_args
        enriched_query = call_args[0][0]
        assert "Previous: discussed p53" in enriched_query
        assert "What is CRISPR?" in enriched_query
