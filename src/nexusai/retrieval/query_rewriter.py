"""Query pre-processing, expansion, and rewriting for enhanced retrieval recall."""

from __future__ import annotations

import re
from typing import List

CONVERSATIONAL_FILLERS = [
    r"^(?:can\s+you\s+(?:please\s+)?tell\s+me\s+(?:about\s+)?|please\s+(?:explain|tell\s+me|find|show\s+me)\s+|i\s+want\s+to\s+know\s+|could\s+you\s+(?:please\s+)?explain\s+|tell\s+me\s+about\s+)",
    r"^(?:what\s+is\s+the\s+difference\s+between\s+|compare\s+|differences\s+between\s+)",
]

PHONETIC_TERM_MAP = {
    r"\blang\s*line\b": "LangChain",
    r"\blang\s*chain\b": "LangChain",
    r"\blang\s*graph\b": "LangGraph",
    r"\bquadrant\b": "Qdrant",
    r"\bfast\s*api\b": "FastAPI",
    r"\bpost\s*gress\b": "PostgreSQL",
}

AMBIGUOUS_TERM_MAP = {
    "langline": ["LangChain", "LangGraph"],
    "lang": ["LangChain", "LangGraph"],
    "quadrant": ["Qdrant", "quadrant"],
}


class QueryRewriter:
    """Pre-processes and expands queries to improve dense and keyword retrieval recall."""

    @staticmethod
    def normalize_terms(query: str) -> str:
        """Normalize common speech-to-text and phonetic misspellings."""
        normalized = query
        for pat, replacement in PHONETIC_TERM_MAP.items():
            normalized = re.sub(pat, replacement, normalized, flags=re.IGNORECASE)
        return normalized

    @staticmethod
    def detect_ambiguity(query: str) -> List[str]:
        """Return candidate terms when a query contains a known ambiguous/misheard token."""
        lower = query.lower()
        for token, candidates in AMBIGUOUS_TERM_MAP.items():
            if re.search(rf"\b{re.escape(token)}\b", lower):
                return list(candidates)
        return []

    @staticmethod
    def clean_conversational_query(query: str) -> str:
        """Strip leading conversational padding and noise."""
        cleaned = query.strip()
        for pat in CONVERSATIONAL_FILLERS:
            cleaned = re.sub(pat, "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"[?!.]+$", "", cleaned).strip()
        return cleaned or query.strip()

    @classmethod
    def expand_comparison(cls, query: str) -> List[str]:
        """Detect comparative queries and extract sub-queries for individual subjects."""
        # e.g., "compare SQL and MySQL" or "SQL vs MySQL" or "difference between X and Y"
        patterns = [
            r"(?:compare|comparison\s+of)\s+([a-zA-Z0-9_\-\s]+?)\s+(?:and|with|to)\s+([a-zA-Z0-9_\-\s]+)",
            r"(?:difference\s+between|differences\s+between)\s+([a-zA-Z0-9_\-\s]+?)\s+and\s+([a-zA-Z0-9_\-\s]+)",
            r"([a-zA-Z0-9_\-]+)\s+(?:vs\.?|versus)\s+([a-zA-Z0-9_\-]+)",
        ]

        for pat in patterns:
            match = re.search(pat, query, re.IGNORECASE)
            if match:
                term_a = match.group(1).strip()
                term_b = match.group(2).strip()
                if term_a and term_b and len(term_a) > 1 and len(term_b) > 1:
                    return [
                        query,
                        f"{term_a} overview features",
                        f"{term_b} overview features",
                        f"{term_a} vs {term_b}",
                    ]

        return [query]

    @classmethod
    def rewrite(cls, query: str) -> List[str]:
        """Generate a focused list of query variants for multi-query retrieval."""
        normalized = cls.normalize_terms(query)
        cleaned = cls.clean_conversational_query(normalized)
        variants: List[str] = [query]

        if normalized and normalized.lower() != query.lower():
            variants.append(normalized)

        if cleaned and cleaned.lower() != query.lower():
            variants.append(cleaned)

        comparative_queries = cls.expand_comparison(query)
        for cq in comparative_queries:
            if cq not in variants:
                variants.append(cq)

        # De-duplicate while preserving insertion order
        seen = set()
        final_queries: List[str] = []
        for q in variants:
            q_norm = q.lower().strip()
            if q_norm and q_norm not in seen:
                seen.add(q_norm)
                final_queries.append(q.strip())

        return final_queries
