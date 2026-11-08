"""Full-featured Retrieval-Augmented Generation (RAG) pipeline."""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Dict, List, Optional

from nexusai.config import get_settings
from nexusai.models.providers import ModelGateway
from nexusai.models.router import ModelRouter
from nexusai.rag.verification import EvidenceVerifier
from nexusai.retrieval.hybrid_search import HybridRetriever
from nexusai.retrieval.reranker import BaseReranker, CrossEncoderReranker
from nexusai.schemas import (
    ChatMessage,
    Citation,
    MessageRole,
    ModelProvider,
    RAGResponse,
    SearchResult,
)

logger = logging.getLogger(__name__)

RAG_SYSTEM_PROMPT = """You are Foxy 3.8B, an expert, conversational AI research assistant.
Provide a clear, fluent, and conversational explanation that directly answers the user's question, grounded strictly in the provided document context below.

Guidelines:
1. Natural Conversational Style: Respond in a fluent, engaging, and articulate conversational tone like an expert explaining a concept directly to the user. Do not simply regurgitate raw text chunks or say "Based on the retrieved document evidence". Speak directly and clearly.
2. Evidence Grounding: Every factual explanation and statement must be strictly grounded in the retrieved context below. Cite the evidence source inline using [Source N] (e.g., [Source 1]).
3. Strict Accuracy: Never fabricate facts, features, or claims that are not supported by the context.
4. Insufficient Evidence: If the provided context does not contain sufficient information to answer the question, state:
   "The available documents do not provide sufficient evidence to answer this question."

Context:
{context}
"""


class RAGPipeline:
    """Coordinates retrieval, reranking, model generation, evidence verification, and citation linking."""

    def __init__(
        self,
        retriever: Optional[HybridRetriever] = None,
        gateway: Optional[ModelGateway] = None,
        router: Optional[ModelRouter] = None,
        verifier: Optional[EvidenceVerifier] = None,
        reranker: Optional[BaseReranker] = None,
    ) -> None:
        self.settings = get_settings()
        self.retriever = retriever or HybridRetriever()
        self.gateway = gateway or ModelGateway()
        self.router = router or ModelRouter()
        self.verifier = verifier or EvidenceVerifier()
        self.reranker = reranker or CrossEncoderReranker()

    def _build_context_and_citation_map(self, results: List[SearchResult]) -> tuple[str, Dict[int, SearchResult]]:
        """Format retrieved passages into numbered context blocks and build a lookup map."""
        blocks: List[str] = []
        lookup: Dict[int, SearchResult] = {}

        for idx, res in enumerate(results, start=1):
            lookup[idx] = res
            source = res.chunk.metadata.get("filename") or res.chunk.metadata.get("source") or "Document"
            page = res.chunk.metadata.get("page")
            page_str = f", Page {page}" if page is not None else ""
            header = f"[Source {idx}: {source}{page_str}]"

            # Normalize whitespace: join word-level line breaks from PDFs while preserving paragraphs
            content = res.chunk.content
            content = re.sub(r"[ \t\r\f\v]+", " ", content)
            content = re.sub(r"(?<!\n)\n(?!\n)", " ", content)
            content = re.sub(r"\n\s*\n+", "\n\n", content).strip()

            blocks.append(f"{header}\n{content}")

        return "\n\n".join(blocks), lookup

    def _extract_citations(self, answer: str, lookup: Dict[int, SearchResult]) -> List[Citation]:
        """Parse [Source N] citation tokens in model answer and map back to metadata."""
        matches = re.findall(r"\[(?:Source\s*)?(\d+)(?::[^\]]*)?\]", answer)
        citations: List[Citation] = []
        seen_sources = set()

        for num_str in matches:
            idx = int(num_str)
            if idx in lookup and idx not in seen_sources:
                seen_sources.add(idx)
                res = lookup[idx]
                source = res.chunk.metadata.get("source") or res.chunk.metadata.get("filename") or "Document"
                page = res.chunk.metadata.get("page")
                clean_text = re.sub(r"\s+", " ", res.chunk.content).strip()
                snippet = clean_text[:160] + "..." if len(clean_text) > 160 else clean_text

                citations.append(
                    Citation(
                        source=str(source),
                        chunk_id=res.chunk.id,
                        page=page,
                        snippet=snippet,
                    )
                )

        # If model cited no sources explicitly but retrieved results exist, map top evidence
        if not citations and lookup:
            top_res = lookup[1]
            source = top_res.chunk.metadata.get("source") or "Document"
            page = top_res.chunk.metadata.get("page")
            clean_text = re.sub(r"\s+", " ", top_res.chunk.content).strip()
            snippet = clean_text[:160] + "..." if len(clean_text) > 160 else clean_text
            citations.append(
                Citation(
                    source=str(source),
                    chunk_id=top_res.chunk.id,
                    page=page,
                    snippet=snippet,
                )
            )

        return citations

    def run(
        self,
        query: str,
        top_k: Optional[int] = None,
        min_score: Optional[float] = None,
        use_hybrid: bool = True,
        verify_evidence: bool = True,
        preferred_provider: Optional[ModelProvider] = None,
        filters: Optional[Dict[str, Any]] = None,
        allowed_document_ids: Optional[List[str]] = None,
    ) -> RAGResponse:
        """Execute the end-to-end RAG workflow for a user question with optional multi-user document isolation."""
        start_time = time.perf_counter()
        k = top_k or self.settings.similarity_top_k
        threshold = min_score if min_score is not None else self.settings.similarity_threshold

        # 1. Routing decision
        routing_decision = self.router.route(query, preferred_provider=preferred_provider)

        # 2. Retrieval
        retrieved_results = self.retriever.retrieve(
            query=query,
            top_k=k * 2,
            min_score=threshold,
            use_hybrid=use_hybrid,
            filters=filters,
            allowed_document_ids=allowed_document_ids,
        )

        # 3. Optional Reranking
        ranked_results = self.reranker.rerank(query=query, results=retrieved_results, top_k=k)

        # 4. Check evidence sufficiency (Abstention check)
        if not ranked_results:
            latency_ms = (time.perf_counter() - start_time) * 1000
            return RAGResponse(
                query=query,
                answer="The available documents do not provide sufficient evidence to answer this question.",
                citations=[],
                retrieved_chunks=[],
                verification=None,
                routing=routing_decision,
                latency_ms=round(latency_ms, 2),
                abstained=True,
            )

        # 5. Context construction
        context_str, lookup = self._build_context_and_citation_map(ranked_results)
        system_content = RAG_SYSTEM_PROMPT.format(context=context_str)

        messages = [
            ChatMessage(role=MessageRole.SYSTEM, content=system_content),
            ChatMessage(role=MessageRole.USER, content=query),
        ]

        # 6. Model generation via Gateway
        model_resp = self.gateway.chat(
            messages=messages,
            provider=routing_decision.selected_provider,
            model=routing_decision.selected_model,
        )
        answer = model_resp.content.strip()

        # Check if the model itself abstained based on prompt instruction
        abstained = "insufficient evidence" in answer.lower() or "not provide sufficient evidence" in answer.lower()

        # 7. Extract citations
        citations = [] if abstained else self._extract_citations(answer, lookup)

        # 8. Evidence verification
        verification = None
        if verify_evidence and not abstained:
            verification = self.verifier.verify(answer, ranked_results)

        latency_ms = (time.perf_counter() - start_time) * 1000
        return RAGResponse(
            query=query,
            answer=answer,
            citations=citations,
            retrieved_chunks=ranked_results,
            verification=verification,
            routing=routing_decision,
            latency_ms=round(latency_ms, 2),
            abstained=abstained,
        )
