"""Evidence verification and factual groundedness checking."""

from __future__ import annotations

import logging
import re
from typing import List, Set

from nexusai.schemas import Chunk, SearchResult, VerificationResult

logger = logging.getLogger(__name__)

STOPWORDS: Set[str] = {
    "the",
    "a",
    "an",
    "is",
    "in",
    "it",
    "its",
    "of",
    "and",
    "or",
    "to",
    "this",
    "that",
    "these",
    "those",
    "for",
    "with",
    "as",
    "was",
    "by",
    "on",
    "at",
    "from",
    "be",
    "are",
    "were",
    "been",
    "have",
    "has",
    "had",
    "do",
    "does",
    "did",
    "can",
    "could",
    "shall",
    "should",
    "will",
    "would",
    "may",
    "might",
    "must",
    "about",
    "all",
    "any",
    "both",
    "but",
    "each",
    "few",
    "more",
    "most",
    "other",
    "some",
    "such",
    "than",
    "too",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "how",
    "also",
    "like",
    "into",
    "between",
    "used",
    "using",
    "allows",
    "allow",
    "helps",
    "well",
    "their",
    "there",
    "here",
    "while",
    "during",
    "just",
    "only",
    "often",
    "even",
    "through",
    "within",
    "without",
    "along",
    "across",
    "source",
    "page",
    "according",
    "context",
    "based",
    "provided",
    "documents",
    "document",
    "available",
}


def _extract_content_tokens(text: str) -> Set[str]:
    """Extract alphanumeric words excluding common grammatical stop words."""
    words = re.findall(r"\b[a-zA-Z0-9_]{3,}\b", text.lower())
    return {w for w in words if w not in STOPWORDS}


class EvidenceVerifier:
    """Evaluates whether generated claims are substantiated by retrieved context passages."""

    def __init__(self, groundedness_threshold: float = 0.5) -> None:
        self.threshold = groundedness_threshold

    def verify(
        self,
        answer: str,
        context_chunks: List[SearchResult | Chunk],
    ) -> VerificationResult:
        """Analyze answer claims against evidence text and determine groundedness."""
        if not answer.strip():
            return VerificationResult(
                is_supported=False,
                confidence_score=0.0,
                explanation="Generated answer was empty.",
                supported_claims=[],
                unsupported_claims=[],
            )

        # Combine all retrieved context into an evidence text corpus
        context_texts = []
        for item in context_chunks:
            if isinstance(item, SearchResult):
                context_texts.append(item.chunk.content)
            elif isinstance(item, Chunk):
                context_texts.append(item.content)
            elif isinstance(item, str):
                context_texts.append(item)

        corpus_text = re.sub(r"\s+", " ", " ".join(context_texts))
        corpus_tokens = _extract_content_tokens(corpus_text)

        if not corpus_tokens:
            return VerificationResult(
                is_supported=False,
                confidence_score=0.0,
                explanation="No evidence corpus tokens available for verification.",
                supported_claims=[],
                unsupported_claims=[answer.strip()],
            )

        # Break answer into sentence claims and bullet items
        raw_sentences = re.split(r"(?<=[.!?])\s+|\n+", answer.strip())
        claims = [s.strip() for s in raw_sentences if len(s.strip()) > 5]

        if not claims:
            claims = [answer.strip()]

        supported_claims: List[str] = []
        unsupported_claims: List[str] = []
        claim_scores: List[float] = []

        for claim in claims:
            claim_tokens = _extract_content_tokens(claim)
            if not claim_tokens:
                supported_claims.append(claim)
                claim_scores.append(1.0)
                continue

            matched = claim_tokens.intersection(corpus_tokens)
            coverage = len(matched) / len(claim_tokens)
            claim_scores.append(coverage)

            if coverage >= self.threshold:
                supported_claims.append(claim)
            else:
                unsupported_claims.append(claim)

        avg_confidence = sum(claim_scores) / len(claim_scores) if claim_scores else 0.0
        is_supported = (avg_confidence >= self.threshold) and (len(unsupported_claims) <= len(supported_claims))

        explanation = (
            f"Verified {len(supported_claims)}/{len(claims)} claim sentences against retrieved evidence. "
            f"Average token grounding coverage: {avg_confidence:.2f} (threshold: {self.threshold})."
        )

        return VerificationResult(
            is_supported=is_supported,
            confidence_score=round(avg_confidence, 2),
            explanation=explanation,
            supported_claims=supported_claims,
            unsupported_claims=unsupported_claims,
        )
