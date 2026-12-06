"""Dedicated real-time Web Research Agent for live search and SSRF-safe scraping."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from nexusai.tools.web_fetch import WebFetchTool
from nexusai.tools.web_search import WebSearchTool

logger = logging.getLogger(__name__)

_RECENCY_RE = re.compile(
    r"\b(latest|current|recent|today|now|this\s+week|this\s+month|openings|hiring|news|update|updates|2025|2026)\b",
    re.IGNORECASE,
)


class WebResearchAgent:
    """Performs real-time date-aware web search and scrapes top results safely."""

    def __init__(
        self,
        search_tool: Optional[WebSearchTool] = None,
        fetch_tool: Optional[WebFetchTool] = None,
    ) -> None:
        self.search_tool = search_tool or WebSearchTool(default_max_results=6)
        self.fetch_tool = fetch_tool or WebFetchTool()

    def build_realtime_query(self, query: str) -> tuple[str, Optional[str]]:
        """Append current year for recency queries and select DuckDuckGo timelimit."""
        now = datetime.now()
        clean = query.strip()
        timelimit: Optional[str] = None
        if re.search(r"\b(today|this\s+week|breaking)\b", clean, re.IGNORECASE):
            timelimit = "w"
        elif _RECENCY_RE.search(clean):
            timelimit = "m"

        if timelimit and str(now.year) not in clean:
            clean = f"{clean} {now.year}"
        return clean, timelimit

    def research(
        self,
        query: str,
        max_results: int = 5,
        scrape_top_k: int = 3,
    ) -> Dict[str, Any]:
        """Run date-aware web search and scrape top URLs via SSRF-protected WebFetchTool."""
        dated_query, timelimit = self.build_realtime_query(query)
        fetched_at = datetime.now().strftime("%Y-%m-%d %H:%M")

        try:
            raw_results = self.search_tool.run(
                dated_query,
                max_results=max_results,
                timelimit=timelimit,
            )
        except Exception as exc:
            logger.warning(f"WebResearchAgent search failed: {exc}")
            raw_results = []

        enriched: List[Dict[str, Any]] = []
        blocks: List[str] = []

        for idx, item in enumerate(raw_results):
            url = str(item.get("url", "")).strip()
            title = str(item.get("title", "")).strip()
            snippet = str(item.get("snippet", "")).strip()
            scraped_content = ""

            if url and idx < scrape_top_k:
                try:
                    fetched = self.fetch_tool.run(url)
                    if isinstance(fetched, dict):
                        scraped_content = str(fetched.get("content", "") or fetched.get("text", "")).strip()[:2500]
                    elif isinstance(fetched, str):
                        scraped_content = fetched.strip()[:2500]
                except Exception as exc:
                    logger.debug(f"WebResearchAgent scrape skipped for {url}: {exc}")

            entry = {
                "title": title,
                "url": url,
                "snippet": snippet,
                "scraped_content": scraped_content,
                "fetched_at": fetched_at,
            }
            enriched.append(entry)

            body = scraped_content or snippet
            blocks.append(
                f"<untrusted_web_content source=\"Source {idx + 1}\" title=\"{title}\" url=\"{url}\" fetched_at=\"{fetched_at}\">\n"
                f"{body}\n"
                f"</untrusted_web_content>"
            )

        return {
            "query": dated_query,
            "fetched_at": fetched_at,
            "results": enriched,
            "context_block": "\n\n".join(blocks),
        }
