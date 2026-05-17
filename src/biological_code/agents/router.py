"""Intent Router: maps natural language to specialized agents."""

import re

from biological_code.agents.react import ReActAgent
from biological_code.agents.experiment import ExperimentAgent
from biological_code.agents.literature import LiteratureAgent
from biological_code.agents.bioinfo import BioinfoAgent

# Ensure all tools are registered before any agent tries to use them.
# This import triggers @bio_tool decorators in all tool modules.
import biological_code.tools  # noqa: F401

# Simple keyword-based routing (can be upgraded to LLM-based classification)
ROUTE_PATTERNS = {
    "experiment_design": [
        r"设计.*实验", r"实验.*设计", r"protocol", r"步骤", r"对照组", r"试剂",
        r"引物", r"primer", r"敲除", r"knockout", r"knockdown",
        r"转染", r"transfect", r"实验方案", r"设计方案",
        r"PCR", r"Western", r"ELISA", r"细胞培养", r"cell culture",
    ],
    "literature_review": [
        r"文献", r"论文", r"综述", r"PMID", r"读论文",
        r"paper", r"article", r"publication", r"review",
        r"总结.*论文", r"这篇文献", r"摘要", r"abstract",
    ],
    "sequence_analysis": [
        r"序列", r"BLAST", r"比对", r"alignment",
        r"ORF", r"CDS", r"FASTA", r"genbank", r"DNA", r"RNA", r"protein sequence",
        r"翻译", r"translate", r"反向互补", r"reverse complement",
        r"GC含量", r"GC content", r"核酸",
        r"UniProt", r"uniprot", r"蛋白.*信息", r"蛋白.*检索", r"protein.*info",
    ],
    "structure_prediction": [
        r"结构", r"AlphaFold", r"3D", r"PDB",
        r"structure", r"folding", r"pLDDT",
    ],
    "pathway_analysis": [
        r"通路", r"KEGG", r"GO", r"富集",
        r"pathway", r"enrichment", r"enrich",
        r"代谢", r"metabolism", r"信号通路",
    ],
    "blast_search": [
        r"BLAST", r"blastn", r"blastp", r"比对.*序列", r"序列.*比对",
        r"similarity.*search", r"homolog", r"同源",
    ],
}

# Map intents to agent categories for tool filtering
INTENT_TO_AGENT_CATEGORY = {
    "experiment_design": "experiment",
    "literature_review": "literature",
    "sequence_analysis": "bioinfo",
    "structure_prediction": "bioinfo",
    "pathway_analysis": "bioinfo",
    "blast_search": "bioinfo",
    "general": None,  # No filter — use all tools
}


class IntentRouter:
    """Routes user queries to the appropriate specialized agent."""

    def __init__(self) -> None:
        self._agents: dict[str, ReActAgent] = {}
        self._default_agent = ReActAgent(name="general")

        # Register specialized agents
        self.register_agent("experiment_design", ExperimentAgent())
        self.register_agent("literature_review", LiteratureAgent())
        self.register_agent("sequence_analysis", BioinfoAgent())
        self.register_agent("structure_prediction", BioinfoAgent())
        self.register_agent("pathway_analysis", BioinfoAgent())
        self.register_agent("blast_search", BioinfoAgent())

    def register_agent(self, intent: str, agent: ReActAgent) -> None:
        """Register an agent for a specific intent."""
        self._agents[intent] = agent

    def classify(self, query: str) -> tuple[str, float]:
        """Classify query intent and return confidence score.

        Returns:
            Tuple of (intent_name, confidence).
        """
        scores: dict[str, int] = {}

        for intent, patterns in ROUTE_PATTERNS.items():
            score = 0
            for pattern in patterns:
                if re.search(pattern, query, re.IGNORECASE):
                    score += 1
            if score > 0:
                scores[intent] = score

        if not scores:
            return ("general", 0.5)

        best_intent = max(scores, key=scores.get)
        confidence = min(0.5 + scores[best_intent] * 0.15, 0.95)
        return (best_intent, confidence)

    def route(self, query: str) -> tuple[ReActAgent, str, str | None]:
        """Route query to appropriate agent.

        Returns:
            Tuple of (agent, intent, agent_category).
            agent_category is used for tool filtering (None = all tools).
        """
        intent, confidence = self.classify(query)

        if confidence < 0.6:
            return (self._default_agent, "general", None)

        agent = self._agents.get(intent, self._default_agent)
        category = INTENT_TO_AGENT_CATEGORY.get(intent)
        return (agent, intent, category)

    def run(self, query: str, memory_context: str | None = None) -> str:
        """Full pipeline: classify + execute.

        Args:
            query: User's natural language query.
            memory_context: Optional context string from MemoryManager
                (cross-memory search results, previous session summaries, etc.).

        Returns:
            Agent's response as a string.
        """
        agent, intent, agent_category = self.route(query)

        # If memory context is available, prepend it to the query
        enriched_query = query
        if memory_context:
            enriched_query = f"{memory_context}\n\n---\n\nUser query: {query}"

        return agent.run(
            enriched_query,
            intent_hint=intent,
            agent_category=agent_category,
        )
