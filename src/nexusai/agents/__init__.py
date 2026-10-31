"""Agents package for NexusAI."""

from __future__ import annotations

from nexusai.agents.workflow import AgentState, AgentWorkflow
from nexusai.schemas import AgentResponse, AgentStep

# Backward-compatibility aliases
ReActAgent = AgentWorkflow
BaseAgent = AgentWorkflow

__all__ = [
    "AgentWorkflow",
    "ReActAgent",
    "BaseAgent",
    "AgentState",
    "AgentStep",
    "AgentResponse",
]
