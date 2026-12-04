"""Web search tool using DuckDuckGo."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from nexusai.tools.registry import BaseTool

logger = logging.getLogger(__name__)


class WebSearchTool(BaseTool):
    """Searches DuckDuckGo for live internet queries, articles, and documentation."""

    name = "web_search"
    description = (
        "Search the web using DuckDuckGo to find real-time information, campus placement "
        "updates, coding documentation, and study resources."
    )
    parameters: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The search keywords or question to look up.",
            },
            "max_results": {
                "type": "integer",
                "description": "Maximum number of search results to return (default 5, max 10).",
            },
        },
        "required": ["query"],
    }

    def __init__(self, default_max_results: int = 5):
        self.default_max_results = default_max_results

    def run(self, query: str, max_results: Optional[int] = None) -> List[Dict[str, str]]:
        """Execute web search and return formatted result snippets."""
        clean_query = query.strip()
        if not clean_query:
            return []

        limit = min(max_results or self.default_max_results, 10)
        try:
            from duckduckgo_search import DDGS

            ddgs = DDGS()
            results = list(ddgs.text(clean_query, max_results=limit))
            formatted: List[Dict[str, str]] = []
            for item in results:
                formatted.append(
                    {
                        "title": str(item.get("title", "")),
                        "url": str(item.get("href", "") or item.get("link", "")),
                        "snippet": str(item.get("body", "") or item.get("snippet", "")),
                    }
                )
            return formatted
        except Exception as e:
            logger.warning(f"DuckDuckGo search failed for query '{clean_query}': {e}")
            raise RuntimeError(f"Web search error: {e}") from e
