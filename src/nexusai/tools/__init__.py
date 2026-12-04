"""Tools package for NexusAI."""

from __future__ import annotations

from nexusai.tools.calculator import CalculatorTool
from nexusai.tools.code_exec import CodeExecTool
from nexusai.tools.codebase_search import CodebaseSearchTool
from nexusai.tools.csv_analysis import CSVAnalysisTool
from nexusai.tools.document_search import DocumentSearchTool
from nexusai.tools.registry import BaseTool, ToolBudget, ToolRegistry
from nexusai.tools.web_fetch import WebFetchTool
from nexusai.tools.web_search import WebSearchTool

__all__ = [
    "BaseTool",
    "ToolBudget",
    "ToolRegistry",
    "CalculatorTool",
    "CodeExecTool",
    "DocumentSearchTool",
    "CSVAnalysisTool",
    "CodebaseSearchTool",
    "WebFetchTool",
    "WebSearchTool",
]
