"""Unit tests for agent layer."""

import pytest

from biological_code.agents.router import IntentRouter
from biological_code.agents.react import ReActAgent
from biological_code.agents.experiment import ExperimentAgent
from biological_code.agents.literature import LiteratureAgent


class TestIntentRouter:
    """Tests for intent classification and routing."""

    def setup_method(self) -> None:
        self.router = IntentRouter()

    def test_classify_experiment(self) -> None:
        """Test that experiment-related queries are classified correctly."""
        intent, confidence = self.router.classify("设计一个CRISPR敲除实验")
        assert intent == "experiment_design"
        assert confidence > 0.5

    def test_classify_literature(self) -> None:
        intent, confidence = self.router.classify("帮我找几篇关于ferroptosis的文献")
        assert intent == "literature_review"
        assert confidence > 0.5

    def test_classify_sequence(self) -> None:
        intent, confidence = self.router.classify("分析这段DNA序列的ORF")
        assert intent == "sequence_analysis"
        assert confidence > 0.5

    def test_classify_structure(self) -> None:
        intent, confidence = self.router.classify("查看BRCA1的AlphaFold结构")
        assert intent == "structure_prediction"
        assert confidence > 0.5

    def test_classify_pathway(self) -> None:
        intent, confidence = self.router.classify("KEGG通路富集分析")
        assert intent == "pathway_analysis"
        assert confidence > 0.5

    def test_classify_general(self) -> None:
        intent, confidence = self.router.classify("hello world")
        assert intent == "general"

    def test_route_returns_agent(self) -> None:
        agent = self.router.route("设计实验方案")
        assert isinstance(agent, ReActAgent)

    def test_route_experiment_returns_experiment_agent(self) -> None:
        agent = self.router.route("设计一个PCR引物实验方案")
        assert isinstance(agent, ExperimentAgent)


class TestExperimentAgent:
    """Tests for ExperimentAgent."""

    def test_is_react_subclass(self) -> None:
        agent = ExperimentAgent()
        assert isinstance(agent, ReActAgent)

    def test_name(self) -> None:
        agent = ExperimentAgent()
        assert agent.name == "experiment_design"

    def test_system_prompt_contains_safety(self) -> None:
        agent = ExperimentAgent()
        prompt = agent._build_system_prompt()
        assert "Safety" in prompt or "safety" in prompt
        assert "Controls" in prompt or "controls" in prompt


class TestLiteratureAgent:
    """Tests for LiteratureAgent."""

    def test_is_react_subclass(self) -> None:
        agent = LiteratureAgent()
        assert isinstance(agent, ReActAgent)

    def test_name(self) -> None:
        agent = LiteratureAgent()
        assert agent.name == "literature"

    def test_system_prompt_contains_citation_rules(self) -> None:
        agent = LiteratureAgent()
        prompt = agent._build_system_prompt()
        assert "PMID" in prompt or "cite" in prompt.lower()
        assert "summar" in prompt.lower()


class TestReActAgent:
    """Tests for ReActAgent."""

    def test_parse_action_final_answer(self) -> None:
        agent = ReActAgent()
        result = agent._parse_action("Thought: done\nAction: final_answer\nInput: the answer is 42")
        assert result is not None
        assert result[0] == "final_answer"

    def test_parse_action_tool_call(self) -> None:
        agent = ReActAgent()
        result = agent._parse_action(
            'Thought: need data\nAction: search_pubmed\nInput: {"query": "CRISPR"}'
        )
        assert result is not None
        assert result[0] == "search_pubmed"
        assert result[1]["query"] == "CRISPR"

    def test_parse_action_none(self) -> None:
        agent = ReActAgent()
        result = agent._parse_action("Just a regular response with no action.")
        assert result is None

    def test_parse_action_invalid_json(self) -> None:
        agent = ReActAgent()
        result = agent._parse_action("Action: test_tool\nInput: not json")
        assert result is not None
        assert result[0] == "test_tool"
        assert "query" in result[1]
