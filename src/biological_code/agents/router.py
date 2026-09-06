"""Intent Router: keyword-based intent classification for horticultural research queries."""

from __future__ import annotations

import json
import re
from typing import Any

# ─── Keyword patterns ─────────────────────────────────────────────────────────

ROUTE_PATTERNS: dict[str, list[str]] = {
    "literature": [
        r"文献", r"论文", r"综述", r"PMID", r"读论文", r"查找.*论文",
        r"paper", r"article", r"publication", r"review",
        r"摘要", r"abstract", r"搜索.*文献", r"找.*文章",
        r"recent.*paper", r"find.*paper", r"search.*article",
    ],
    "experiment": [
        r"设计.*实验", r"实验.*方案", r"protocol", r"步骤", r"对照组",
        r"试剂", r"引物", r"primer", r"PCR", r"Western", r"ELISA",
        r"培养", r"culture", r"转基因", r"transgenic",
        r"品种.*比较", r"性状.*观测", r"田间.*试验",
    ],
    "sequence": [
        r"序列", r"BLAST", r"比对", r"alignment", r"ORF", r"CDS",
        r"FASTA", r"DNA", r"RNA", r"翻译.*序列", r"reverse complement",
        r"GC含量", r"GC content", r"碱基", r"密码子", r"codon",
    ],
    "pdf": [
        r"PDF", r"pdf", r"CAJ", r"caj", r"解析.*论文", r"解析.*文献",
        r"提取.*内容", r"读取.*PDF", r"读取.*论文",
    ],
}

INTENT_DESCRIPTIONS: dict[str, str] = {
    "literature": "文献检索与综述",
    "experiment": "实验方案设计",
    "sequence": "序列分析与比对",
    "pdf": "文献解析",
    "general": "通用问答",
}


class IntentResult:
    """Result of intent classification."""

    def __init__(
        self,
        intent: str,
        confidence: float,
        matched_patterns: list[str] | None = None,
    ) -> None:
        self.intent = intent
        self.confidence = confidence
        self.matched_patterns = matched_patterns or []

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "confidence": self.confidence,
            "description": INTENT_DESCRIPTIONS.get(self.intent, ""),
        }


def classify_intent(query: str) -> IntentResult:
    """Classify user query using keyword patterns.

    Returns IntentResult with intent name and confidence score.
    """
    # Count matches per category
    scores: dict[str, list[str]] = {}
    for category, patterns in ROUTE_PATTERNS.items():
        matched = []
        for pattern in patterns:
            if re.search(pattern, query, re.IGNORECASE):
                matched.append(pattern)
        if matched:
            scores[category] = matched

    if not scores:
        return IntentResult("general", 0.3)

    # Pick the category with most matches
    best = max(scores, key=lambda k: len(scores[k]))
    match_count = len(scores[best])
    # Confidence: proportional to match count (max 1.0)
    confidence = min(0.5 + match_count * 0.15, 0.98)

    return IntentResult(best, confidence, scores[best])


# ─── Legacy router class (backward-compatible) ────────────────────────────────


class IntentRouter:
    """Simple intent router for horticultural research queries.

    Now lightweight — only does intent classification without agent dispatch.
    """

    def __init__(self) -> None:
        self.name = "router"

    def classify(self, query: str) -> IntentResult:
        """Classify a query and return intent."""
        return classify_intent(query)

    def run(self, query: str, history: list[dict[str, str]] | None = None):
        """Run classification + agent execution (backward compatible).

        Now delegates to the unified agent.
        """
        intent = self.classify(query)
        # Defer to agent module for execution
        from biological_code.agent import run_agent
        return run_agent(query, intent=intent, history=history)
