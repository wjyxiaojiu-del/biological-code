"""DEPRECATED: Use biological_code.agent instead.

This module is kept for backward compatibility.
"""

from biological_code.agent import Agent, AgentResult, get_agent, run_agent
from warnings import warn

warn("biological_code.agents.react is deprecated. Use biological_code.agent instead.", DeprecationWarning, stacklevel=2)

ReActAgent = Agent
StructuredOutput = AgentResult

__all__ = ["Agent", "AgentResult", "get_agent", "run_agent"]
