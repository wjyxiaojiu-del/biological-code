"""Evaluation metrics for Agent benchmark.

Computes intent accuracy, tool call accuracy, argument accuracy,
task completion, and latency from benchmark run results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CaseResult:
    """Result of running a single benchmark case."""

    case_id: str
    category: str
    query: str
    expected_intent: str
    actual_intent: str
    expected_tools: list[str]
    actual_tools: list[str]
    must_mention: list[str]
    response: str
    latency_ms: float
    intent_correct: bool = False
    tool_correct: bool = False
    completion: bool = False
    mentions_ok: bool = False


@dataclass
class EvaluationMetrics:
    """Aggregated evaluation metrics."""

    total_cases: int = 0
    intent_accuracy: float = 0.0
    tool_call_accuracy: float = 0.0
    task_completion: float = 0.0
    avg_latency_ms: float = 0.0
    per_category: dict[str, dict[str, float]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_cases": self.total_cases,
            "intent_accuracy": round(self.intent_accuracy, 3),
            "tool_call_accuracy": round(self.tool_call_accuracy, 3),
            "task_completion": round(self.task_completion, 3),
            "avg_latency_ms": round(self.avg_latency_ms, 1),
            "per_category": self.per_category,
        }

    def summary_table(self) -> str:
        """Return a markdown-friendly summary table."""
        lines = [
            "| Metric | Value |",
            "|--------|------:|",
            f"| Total Cases | {self.total_cases} |",
            f"| Intent Accuracy | {self.intent_accuracy:.1%} |",
            f"| Tool Call Accuracy | {self.tool_call_accuracy:.1%} |",
            f"| Task Completion | {self.task_completion:.1%} |",
            f"| Avg Latency | {self.avg_latency_ms:.0f} ms |",
            "",
        ]
        if self.per_category:
            lines.append("**Per-Category Breakdown:**")
            lines.append("")
            lines.append("| Category | Intent Acc | Tool Acc | Completion | Cases |")
            lines.append("|----------|----------:|---------:|-----------:|------:|")
            for cat, m in self.per_category.items():
                lines.append(
                    f"| {cat} | {m['intent_accuracy']:.1%} | "
                    f"{m['tool_call_accuracy']:.1%} | "
                    f"{m['task_completion']:.1%} | "
                    f"{m['count']} |"
                )
        return "\n".join(lines)


def compute_metrics(results: list[CaseResult]) -> EvaluationMetrics:
    """Compute aggregate metrics from a list of case results."""
    if not results:
        return EvaluationMetrics()

    total = len(results)
    intent_correct = sum(1 for r in results if r.intent_correct)
    tool_correct = sum(1 for r in results if r.tool_correct)
    completion = sum(1 for r in results if r.completion)
    total_latency = sum(r.latency_ms for r in results)

    # Per-category
    categories: dict[str, list[CaseResult]] = {}
    for r in results:
        categories.setdefault(r.category, []).append(r)

    per_category = {}
    for cat, cases in categories.items():
        n = len(cases)
        per_category[cat] = {
            "count": n,
            "intent_accuracy": sum(1 for c in cases if c.intent_correct) / n,
            "tool_call_accuracy": sum(1 for c in cases if c.tool_correct) / n,
            "task_completion": sum(1 for c in cases if c.completion) / n,
        }

    return EvaluationMetrics(
        total_cases=total,
        intent_accuracy=intent_correct / total,
        tool_call_accuracy=tool_correct / total,
        task_completion=completion / total,
        avg_latency_ms=total_latency / total,
        per_category=per_category,
    )
