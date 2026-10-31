"""Document search tool interfacing with the vector and hybrid retrieval systems."""

from __future__ import annotations

from typing import Any, List, Optional

from nexusai.retrieval.hybrid_search import HybridRetriever
from nexusai.tools.registry import BaseTool


class DocumentSearchTool(BaseTool):
    """Searches indexed documents and returns relevant textual passages with source metadata."""

    name = "document_search"
    description = (
        "Searches the knowledge base of indexed documents for evidence relevant to a question or keyword query."
    )
    parameters = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The search query to match against documents.",
            },
            "top_k": {
                "type": "integer",
                "description": "Maximum number of passages to retrieve (default: 3).",
                "default": 3,
            },
        },
        "required": ["query"],
    }

    def __init__(self, retriever: Optional[HybridRetriever] = None) -> None:
        self.retriever = retriever or HybridRetriever()

    def run(self, query: str, top_k: int = 3, **kwargs: Any) -> Any:
        if not query or not query.strip():
            raise ValueError("Query string cannot be empty.")

        results = self.retriever.retrieve(query=query.strip(), top_k=top_k)
        if not results:
            return "No matching documents found in knowledge base."

        output_lines: List[str] = []
        for idx, r in enumerate(results, start=1):
            source = r.chunk.metadata.get("filename") or r.chunk.metadata.get("source") or "Document"
            page = r.chunk.metadata.get("page")
            page_info = f", Page {page}" if page else ""
            header = f"[Result {idx}: {source}{page_info}] (Score: {r.score:.3f})"
            output_lines.append(f"{header}\n{r.chunk.content}")

        return "\n\n".join(output_lines)
