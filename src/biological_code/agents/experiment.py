"""Specialized agent for experimental design."""

from biological_code.agents.react import ReActAgent


class ExperimentAgent(ReActAgent):
    """Agent specialized in designing biological experiments.

    Uses the experiment.j2 template via PromptCache, which includes
    protocol generation guidelines, safety checks, and controls.
    """

    def __init__(self) -> None:
        super().__init__(name="experiment_design", max_steps=8)
