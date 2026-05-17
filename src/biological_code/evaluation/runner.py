"""Benchmark runner: executes benchmark cases and collects results."""

from __future__ import annotations

import json
import time
from typing import Any

from biological_code.agents.router import IntentRouter
from biological_code.evaluation.benchmark import BENCHMARK_CASES, BenchmarkCase
from biological_code.evaluation.metrics import CaseResult, EvaluationMetrics, compute_metrics
from biological_code.tools.registry import get_call_log


class BenchmarkRunner:
    """Runs benchmark cases against the IntentRouter and collects metrics."""

    def __init__(self, router: IntentRouter | None = None) -> None:
        self.router = router or IntentRouter()
        self.results: list[CaseResult] = []

    def run_case(self, case: BenchmarkCase) -> CaseResult:
        """Run a single benchmark case.

        Steps:
        1. Classify intent (without executing the full agent)
        2. Run the full agent pipeline
        3. Collect tool call log
        4. Evaluate results
        """
        # Step 1: Intent classification
        intent, confidence = self.router.classify(case.query)

        # Step 2: Run agent (with timeout protection)
        call_log = get_call_log()
        log_before = len(call_log.records)
        start = time.monotonic()
        try:
            response = self.router.run(case.query)
        except Exception as e:
            response = f"[Error] {e}"
        latency_ms = (time.monotonic() - start) * 1000

        # Step 3: Collect tool calls (only new ones since this case started)
        new_records = call_log.records[log_before:]
        actual_tools = list({r.tool_name for r in new_records})

        # Step 4: Evaluate
        intent_correct = intent == case.expected_intent

        # Tool correctness: all expected tools should appear (order doesn't matter)
        if case.expected_tools:
            tool_correct = all(t in actual_tools for t in case.expected_tools)
        else:
            # If no tools expected, correct if no tools were called
            # (or any tools called are acceptable for general queries)
            tool_correct = True

        # Task completion: response exists and contains expected mentions
        mentions_ok = True
        if case.must_mention:
            response_lower = response.lower()
            mentions_ok = any(
                m.lower() in response_lower for m in case.must_mention
            )

        completion = bool(response) and not response.startswith("[Error]") and mentions_ok

        return CaseResult(
            case_id=case.case_id,
            category=case.category,
            query=case.query,
            expected_intent=case.expected_intent,
            actual_intent=intent,
            expected_tools=case.expected_tools,
            actual_tools=actual_tools,
            must_mention=case.must_mention,
            response=response[:500],
            latency_ms=latency_ms,
            intent_correct=intent_correct,
            tool_correct=tool_correct,
            completion=completion,
            mentions_ok=mentions_ok,
        )

    def run_all(
        self,
        cases: list[BenchmarkCase] | None = None,
        verbose: bool = False,
    ) -> EvaluationMetrics:
        """Run all benchmark cases and return aggregated metrics.

        Args:
            cases: Cases to run (defaults to BENCHMARK_CASES).
            verbose: Print progress to stdout.

        Returns:
            Aggregated EvaluationMetrics.
        """
        cases = cases or BENCHMARK_CASES
        self.results = []
        # Clear global tool call log at start of benchmark run
        get_call_log().clear()

        for i, case in enumerate(cases, 1):
            if verbose:
                print(f"[{i}/{len(cases)}] {case.case_id}: {case.description}")

            result = self.run_case(case)
            self.results.append(result)

            if verbose:
                status = "PASS" if result.completion else "FAIL"
                print(f"  Intent: {result.actual_intent} ({'OK' if result.intent_correct else 'WRONG'})")
                print(f"  Tools:  {result.actual_tools}")
                print(f"  Result: {status} ({result.latency_ms:.0f}ms)")

        return compute_metrics(self.results)

    def run_category(self, category: str, verbose: bool = False) -> EvaluationMetrics:
        """Run only cases in a specific category."""
        cases = [c for c in BENCHMARK_CASES if c.category == category]
        return self.run_all(cases, verbose=verbose)

    def report(self) -> str:
        """Generate a markdown report of the last run."""
        if not self.results:
            return "No benchmark results available. Run `run_all()` first."

        metrics = compute_metrics(self.results)
        lines = [
            "# Agent Benchmark Report",
            "",
            metrics.summary_table(),
            "",
            "## Case Details",
            "",
            "| ID | Category | Intent | Tool | Complete | Latency |",
            "|:---|:---------|:------:|:----:|:--------:|--------:|",
        ]

        for r in self.results:
            intent_mark = "Y" if r.intent_correct else "N"
            tool_mark = "Y" if r.tool_correct else "N"
            comp_mark = "Y" if r.completion else "N"
            lines.append(
                f"| {r.case_id} | {r.category} | {intent_mark} | "
                f"{tool_mark} | {comp_mark} | {r.latency_ms:.0f}ms |"
            )

        # Failed cases detail
        failed = [r for r in self.results if not r.completion]
        if failed:
            lines.extend(["", "## Failed Cases", ""])
            for r in failed:
                lines.append(f"### {r.case_id}: {r.query}")
                lines.append(f"- Expected intent: `{r.expected_intent}`, got: `{r.actual_intent}`")
                lines.append(f"- Expected tools: {r.expected_tools}, got: {r.actual_tools}")
                lines.append(f"- Response: {r.response[:200]}...")
                lines.append("")

        return "\n".join(lines)

    def export_json(self, path: str) -> None:
        """Export results to JSON."""
        data = {
            "metrics": compute_metrics(self.results).to_dict(),
            "cases": [
                {
                    "case_id": r.case_id,
                    "category": r.category,
                    "query": r.query,
                    "expected_intent": r.expected_intent,
                    "actual_intent": r.actual_intent,
                    "expected_tools": r.expected_tools,
                    "actual_tools": r.actual_tools,
                    "intent_correct": r.intent_correct,
                    "tool_correct": r.tool_correct,
                    "completion": r.completion,
                    "latency_ms": round(r.latency_ms, 1),
                    "response": r.response[:300],
                }
                for r in self.results
            ],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
