"""Specialized agent for bioinformatics analysis."""

from biological_code.agents.react import ReActAgent


class BioinfoAgent(ReActAgent):
    """Agent specialized in bioinformatics tasks.

    Handles sequence analysis, protein search, pathway queries,
    BLAST searches, and structural predictions.

    Uses the bioinfo.j2 template via PromptCache when available.
    """

    def __init__(self) -> None:
        super().__init__(name="bioinfo", max_steps=8)
