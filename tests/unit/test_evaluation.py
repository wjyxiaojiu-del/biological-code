"""Unit tests for tool registry enhancements and evaluation framework."""

import pytest

from biological_code.tools.registry import (
    ToolRegistry,
    ToolMetadata,
    ToolCallLog,
    ToolCallRecord,
    bio_tool,
    get_registry,
    get_call_log,
    AGENT_CATEGORIES,
)
from biological_code.evaluation.benchmark import BENCHMARK_CASES, BenchmarkCase
from biological_code.evaluation.metrics import (
    CaseResult,
    EvaluationMetrics,
    compute_metrics,
)


class TestToolRegistryEnhancements:
    """Tests for agent categories and call log in tool registry."""

    def test_agent_category_on_metadata(self) -> None:
        registry = ToolRegistry()

        @bio_tool(name="test_cat_tool", description="test", agent="literature")
        def my_tool(x: str) -> dict:
            return {"x": x}

        tool = registry.get("test_cat_tool")
        assert tool.agent == "literature"

    def test_list_tools_by_agent(self) -> None:
        registry = ToolRegistry()

        @bio_tool(name="lit_tool_1", description="test", agent="literature")
        def lit1(x: str) -> dict:
            return {}

        @bio_tool(name="bio_tool_1", description="test", agent="bioinfo")
        def bio1(x: str) -> dict:
            return {}

        lit_tools = registry.list_tools_by_agent("literature")
        assert "lit_tool_1" in lit_tools

        bio_tools = registry.list_tools_by_agent("bioinfo")
        assert "bio_tool_1" in bio_tools

    def test_schemas_for_agent(self) -> None:
        registry = ToolRegistry()

        @bio_tool(name="lit_schema_1", description="test lit", agent="literature")
        def lit_s(x: str) -> dict:
            return {}

        schemas = registry.schemas_for_agent("literature")
        names = [s["function"]["name"] for s in schemas]
        assert "lit_schema_1" in names

    def test_valid_agent_categories(self) -> None:
        assert "literature" in AGENT_CATEGORIES
        assert "experiment" in AGENT_CATEGORIES
        assert "bioinfo" in AGENT_CATEGORIES
        assert "general" in AGENT_CATEGORIES

    def test_default_agent_is_general(self) -> None:
        registry = ToolRegistry()

        @bio_tool(name="default_cat_tool", description="test")
        def my_tool(x: str) -> dict:
            return {}

        tool = registry.get("default_cat_tool")
        assert tool.agent == "general"


class TestToolCallLog:
    """Tests for the tool call logging system."""

    def test_call_log_records_success(self) -> None:
        log = ToolCallLog()
        log.add(ToolCallRecord(
            tool_name="test_tool",
            agent="literature",
            arguments={"q": "test"},
            success=True,
            latency_ms=100.0,
            result_summary="ok",
        ))
        assert len(log.records) == 1
        assert log.records[0].success is True

    def test_call_log_records_failure(self) -> None:
        log = ToolCallLog()
        log.add(ToolCallRecord(
            tool_name="test_tool",
            agent="bioinfo",
            arguments={"q": "test"},
            success=False,
            latency_ms=50.0,
            error="connection timeout",
        ))
        assert len(log.records) == 1
        assert log.records[0].success is False

    def test_call_log_summary(self) -> None:
        log = ToolCallLog()
        log.add(ToolCallRecord("t1", "literature", {}, True, 100.0))
        log.add(ToolCallRecord("t2", "bioinfo", {}, False, 200.0, error="fail"))
        summary = log.summary()
        assert summary["total_calls"] == 2
        assert summary["success_count"] == 1
        assert summary["failure_count"] == 1
        assert summary["avg_latency_ms"] == 150.0
        assert "t1" in summary["tools_used"]

    def test_call_log_to_dicts(self) -> None:
        log = ToolCallLog()
        log.add(ToolCallRecord("t1", "literature", {"x": 1}, True, 50.0, "result"))
        dicts = log.to_dicts()
        assert len(dicts) == 1
        assert dicts[0]["tool"] == "t1"
        assert dicts[0]["agent"] == "literature"

    def test_call_log_clear(self) -> None:
        log = ToolCallLog()
        log.add(ToolCallRecord("t1", "general", {}, True, 10.0))
        log.clear()
        assert len(log.records) == 0


class TestBenchmarkCases:
    """Tests for benchmark case definitions."""

    def test_benchmark_cases_exist(self) -> None:
        assert len(BENCHMARK_CASES) > 0

    def test_all_cases_have_required_fields(self) -> None:
        for case in BENCHMARK_CASES:
            assert case.case_id
            assert case.category
            assert case.query
            assert case.expected_intent

    def test_all_categories_covered(self) -> None:
        categories = {c.category for c in BENCHMARK_CASES}
        assert "literature" in categories
        assert "experiment" in categories
        assert "bioinfo" in categories
        assert "mixed" in categories

    def test_case_ids_unique(self) -> None:
        ids = [c.case_id for c in BENCHMARK_CASES]
        assert len(ids) == len(set(ids))

    def test_total_case_count(self) -> None:
        assert len(BENCHMARK_CASES) == 20


class TestEvaluationMetrics:
    """Tests for metrics computation."""

    def _make_result(
        self,
        case_id: str,
        category: str,
        intent_correct: bool,
        tool_correct: bool,
        completion: bool,
        latency: float = 100.0,
    ) -> CaseResult:
        return CaseResult(
            case_id=case_id,
            category=category,
            query="test query",
            expected_intent="test",
            actual_intent="test" if intent_correct else "wrong",
            expected_tools=[],
            actual_tools=[],
            must_mention=[],
            response="test response",
            latency_ms=latency,
            intent_correct=intent_correct,
            tool_correct=tool_correct,
            completion=completion,
        )

    def test_compute_metrics_all_pass(self) -> None:
        results = [
            self._make_result("1", "literature", True, True, True, 100),
            self._make_result("2", "bioinfo", True, True, True, 200),
        ]
        metrics = compute_metrics(results)
        assert metrics.total_cases == 2
        assert metrics.intent_accuracy == 1.0
        assert metrics.tool_call_accuracy == 1.0
        assert metrics.task_completion == 1.0
        assert metrics.avg_latency_ms == 150.0

    def test_compute_metrics_mixed(self) -> None:
        results = [
            self._make_result("1", "literature", True, True, True),
            self._make_result("2", "literature", False, True, False),
        ]
        metrics = compute_metrics(results)
        assert metrics.intent_accuracy == 0.5
        assert metrics.task_completion == 0.5

    def test_compute_metrics_empty(self) -> None:
        metrics = compute_metrics([])
        assert metrics.total_cases == 0

    def test_per_category_breakdown(self) -> None:
        results = [
            self._make_result("1", "literature", True, True, True),
            self._make_result("2", "bioinfo", False, False, False),
        ]
        metrics = compute_metrics(results)
        assert "literature" in metrics.per_category
        assert "bioinfo" in metrics.per_category
        assert metrics.per_category["literature"]["intent_accuracy"] == 1.0
        assert metrics.per_category["bioinfo"]["intent_accuracy"] == 0.0

    def test_metrics_to_dict(self) -> None:
        results = [self._make_result("1", "literature", True, True, True)]
        metrics = compute_metrics(results)
        d = metrics.to_dict()
        assert "total_cases" in d
        assert "intent_accuracy" in d

    def test_summary_table_format(self) -> None:
        results = [self._make_result("1", "literature", True, True, True)]
        metrics = compute_metrics(results)
        table = metrics.summary_table()
        assert "| Metric | Value |" in table
        assert "Intent Accuracy" in table
