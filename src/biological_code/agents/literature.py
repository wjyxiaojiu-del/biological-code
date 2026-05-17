"""Specialized agent for literature review and paper analysis."""

from biological_code.agents.react import ReActAgent


class LiteratureAgent(ReActAgent):
    """Agent specialized in scientific literature analysis.

    Uses the literature.j2 template via PromptCache, which includes
    citation standards, paper summarization format, and synthesis methods.
    """

    def __init__(self) -> None:
        super().__init__(name="literature", max_steps=8)
