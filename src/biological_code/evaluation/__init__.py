"""Agent evaluation framework: benchmark cases, metrics, and runner."""

from biological_code.evaluation.benchmark import BENCHMARK_CASES, BenchmarkCase
from biological_code.evaluation.metrics import EvaluationMetrics, compute_metrics

__all__ = [
    "BENCHMARK_CASES",
    "BenchmarkCase",
    "EvaluationMetrics",
    "compute_metrics",
    "BenchmarkRunner",
]


def __getattr__(name: str):
    if name == "BenchmarkRunner":
        from biological_code.evaluation.runner import BenchmarkRunner
        return BenchmarkRunner
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
