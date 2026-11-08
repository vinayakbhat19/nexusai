"""Unified AI Assistant service integrating memory, caching, routing, tools, retrieval, and streaming."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Dict, Iterator, List, Optional

from nexusai.cache.response_cache import get_cache
from nexusai.config import get_settings
from nexusai.db.repository import get_repository
from nexusai.models.providers import ModelGateway
from nexusai.models.router import ModelRouter
from nexusai.rag.verification import EvidenceVerifier
from nexusai.retrieval.hybrid_search import HybridRetriever
from nexusai.retrieval.reranker import CrossEncoderReranker
from nexusai.retrieval.vector_store import QdrantVectorStore
from nexusai.schemas import ChatMessage, Citation, MessageRole, ModelProvider, TaskType, ToolCall
from nexusai.tools.calculator import CalculatorTool
from nexusai.tools.codebase_search import CodebaseSearchTool
from nexusai.tools.csv_analysis import CSVAnalysisTool
from nexusai.tools.document_search import DocumentSearchTool
from nexusai.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

UNIFIED_SYSTEM_PROMPT = """You are Foxy 3.8B, an advanced, conversational AI assistant with integrated document evidence and computational tools.

Guidelines:
1. Natural & Conversational Tone: Respond in a fluent, friendly, and engaging conversational style like an expert engineering partner.
2. Direct Answers: Answer the user's question directly and clearly using clean Markdown paragraphs, bullet points, or code blocks where appropriate.
3. Grounding & Citations: When retrieved document context is provided below, base your factual claims strictly on that evidence. Include inline citations such as [Source 1], [Source 2] at the end of statements backed by that source.
4. Tool Results: If tools were executed, seamlessly incorporate the findings into your conversational response.
5. Strict Honesty: Never fabricate facts, citations, or parameters.
6. Contextual Requests:
   - If the user asks to compare uploaded documents and no documents have been attached or retrieved, politely explain that no documents are currently uploaded and instruct them to attach documents using the paperclip icon in the composer.
   - If the user asks to explore or explain a codebase and no external repository is connected, explain the system architecture or describe what input is needed.

{context_block}
"""


class UnifiedChatService:
    """Orchestrates all capabilities behind the single ChatGPT-style user experience."""

    _instance: Optional[UnifiedChatService] = None

    def __init__(
        self,
        retriever: Optional[HybridRetriever] = None,
        gateway: Optional[ModelGateway] = None,
        router: Optional[ModelRouter] = None,
        tool_registry: Optional[ToolRegistry] = None,
    ) -> None:
        self.settings = get_settings()
        self.repo = get_repository()
        self.cache = get_cache()

        vstore = QdrantVectorStore()
        self.retriever = retriever or HybridRetriever(vector_store=vstore)
        self.gateway = gateway or ModelGateway()
        self.router = router or ModelRouter()
        self.verifier = EvidenceVerifier()
        self.reranker = CrossEncoderReranker()

        # Tool registry
        self.tool_registry = tool_registry or ToolRegistry()
        if not self.tool_registry.get("calculator"):
            self.tool_registry.register(CalculatorTool())
            self.tool_registry.register(DocumentSearchTool(retriever=self.retriever))
            self.tool_registry.register(CSVAnalysisTool())
            self.tool_registry.register(CodebaseSearchTool())

    def _extract_citations(self, answer: str, lookup: Dict[int, Any]) -> List[Citation]:
        matches = re.findall(r"\[(?:Source\s*)?(\d+)(?::[^\]]*)?\]", answer)
        citations: List[Citation] = []
        seen = set()

        for num_str in matches:
            idx = int(num_str)
            if idx in lookup and idx not in seen:
                seen.add(idx)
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

    def stream_chat(
        self,
        conversation_id: str,
        query: str,
        attachments: Optional[List[Dict[str, Any]]] = None,
        preferred_provider: Optional[str] = None,
        verify_grounding: bool = True,
        user_id: str = "default_user",
    ) -> Iterator[str]:
        """Stream assistant response through Server-Sent Events (SSE) adhering to the complete unified workflow."""
        t_req_start = time.perf_counter()

        # Step 1: Ensure conversation exists or create one with intelligent title
        conv = self.repo.get_conversation(conversation_id, user_id=user_id)
        if not conv:
            first_title = query[:36].replace("\n", " ").strip() or "New Conversation"
            self.repo.create_conversation(title=first_title, user_id=user_id, conversation_id=conversation_id)

        # Step 2: Store user message in persistent database
        self.repo.add_message(
            conversation_id=conversation_id,
            role="user",
            content=query,
            attachments=attachments or [],
        )

        yield f"data: {json.dumps({'event': 'start', 'conversation_id': conversation_id})}\n\n"

        # Step 3: Determine target model provider via routing
        pref_prov = ModelProvider(preferred_provider) if preferred_provider else None
        t_route_start = time.perf_counter()
        routing = self.router.route(query, preferred_provider=pref_prov)
        routing_ms = (time.perf_counter() - t_route_start) * 1000

        yield f"data: {json.dumps({'event': 'routing', 'data': routing.model_dump(), 'routing_ms': round(routing_ms, 2)})}\n\n"

        # Step 4: Check Response Cache (User-scoped)
        t_cache_start = time.perf_counter()
        cached = self.cache.get(
            query=query,
            model=routing.selected_model,
            user_id=user_id,
            use_retrieval=True,
        )
        cache_lookup_ms = (time.perf_counter() - t_cache_start) * 1000

        if cached:
            # Cache Hit: stream cached answer token-by-token for seamless unified experience
            logger.info(f"Cache hit for query: '{query[:40]}...' ({cache_lookup_ms:.2f}ms)")
            answer_text = cached["answer"]
            words = answer_text.split(" ")
            for i, w in enumerate(words):
                tok = w + (" " if i < len(words) - 1 else "")
                yield f"data: {json.dumps({'event': 'token', 'token': tok})}\n\n"

            if cached.get("citations"):
                yield f"data: {json.dumps({'event': 'citations', 'data': cached['citations']})}\n\n"

            if cached.get("verification"):
                yield f"data: {json.dumps({'event': 'verification', 'data': cached['verification']})}\n\n"

            total_ms = (time.perf_counter() - t_req_start) * 1000

            # Store assistant response in DB
            self.repo.add_message(
                conversation_id=conversation_id,
                role="assistant",
                content=answer_text,
                citations=cached.get("citations", []),
                metadata={"cache_hit": True, "total_latency_ms": round(total_ms, 2)},
            )

            # Record telemetry
            self.repo.log_telemetry(
                conversation_id=conversation_id,
                user_id=user_id,
                request_type=routing.task_type.value,
                provider=routing.selected_provider.value,
                model=routing.selected_model,
                cache_hit=True,
                ttft_ms=round(cache_lookup_ms, 2),
                total_latency_ms=round(total_ms, 2),
            )

            yield f"data: {json.dumps({'event': 'done', 'cache_hit': True, 'ttft_ms': round(cache_lookup_ms, 2), 'e2e_ttft_ms': round(cache_lookup_ms, 2), 'total_latency_ms': round(total_ms, 2)})}\n\n"
            return

        # Step 5: Cache Miss -> Contextual Memory, Tools, Retrieval
        recent_messages = self.repo.get_recent_messages(
            conversation_id=conversation_id, limit=self.settings.context_window_messages
        )

        context_blocks = []
        retrieved_chunks = []
        lookup: Dict[int, Any] = {}
        retrieval_ms = 0.0

        # 5a. Check if task requires tools (e.g. calculator or csv analysis)
        if routing.task_type == TaskType.TOOL_CALL:
            if "calculate" in query.lower() or "sqrt" in query.lower() or any(c in query for c in "+-*/^"):
                # Extract expression
                expr_match = re.search(
                    r"(?:calculate|eval|what is|compute)?\s*([0-9\.\s\+\-\*\/\(\)\^\%]+)", query, re.I
                )
                expr = expr_match.group(1).strip() if expr_match else query
                yield f"data: {json.dumps({'event': 'tool_start', 'tool': 'calculator', 'arguments': {'expression': expr}})}\n\n"
                tool_res = self.tool_registry.execute(ToolCall(name="calculator", arguments={"expression": expr}))
                yield f"data: {json.dumps({'event': 'tool_done', 'tool': 'calculator', 'result': tool_res.output})}\n\n"
                context_blocks.append(f"Tool Execution [Calculator]:\nInput: {expr}\nResult: {tool_res.output}")

        # 5b. Document Retrieval: user-scoped authorized documents
        indexed_count = self.retriever.vector_store.count()
        if indexed_count > 0:
            authorized_doc_ids = self.repo.get_authorized_document_ids(user_id)
            # If authenticated user has no uploaded documents, do not retrieve other users' documents
            # If guest/default_user in dev mode has no explicitly associated documents, allow searching all indexed
            doc_filter_ids = authorized_doc_ids if (user_id != "default_user" or authorized_doc_ids) else None

            if doc_filter_ids is None or len(doc_filter_ids) > 0:
                retrieval_start = time.perf_counter()
                results = self.retriever.retrieve(
                    query=query,
                    top_k=self.settings.similarity_top_k * 2,
                    allowed_document_ids=doc_filter_ids,
                )
                ranked = self.reranker.rerank(query=query, results=results, top_k=self.settings.similarity_top_k)
                retrieval_ms = (time.perf_counter() - retrieval_start) * 1000

                if ranked:
                    retrieved_chunks = ranked
                    doc_blocks = []
                    for idx, r in enumerate(ranked, start=1):
                        lookup[idx] = r
                        src = r.chunk.metadata.get("filename") or r.chunk.metadata.get("source") or "Document"
                        page = r.chunk.metadata.get("page")
                        page_str = f", Page {page}" if page is not None else ""
                        clean_content = re.sub(r"[ \t\r\f\v]+", " ", r.chunk.content)
                        clean_content = re.sub(r"(?<!\n)\n(?!\n)", " ", clean_content)
                        clean_content = re.sub(r"\n\s*\n+", "\n\n", clean_content).strip()
                        doc_blocks.append(f"[Source {idx}: {src}{page_str}]\n{clean_content}")

                    context_blocks.append("Document Evidence Context:\n" + "\n\n".join(doc_blocks))

        full_context_str = "\n\n".join(context_blocks)
        system_content = UNIFIED_SYSTEM_PROMPT.format(
            context_block=f"Retrieved Evidence:\n{full_context_str}" if full_context_str else ""
        )

        # Assemble messages: System -> Memory -> Latest User
        llm_messages: List[ChatMessage] = [ChatMessage(role=MessageRole.SYSTEM, content=system_content)]

        # Add recent conversation history (excluding the very latest user message we just inserted)
        for m in recent_messages[:-1]:
            role = MessageRole.USER if m["role"] == "user" else MessageRole.ASSISTANT
            llm_messages.append(ChatMessage(role=role, content=m["content"]))

        llm_messages.append(ChatMessage(role=MessageRole.USER, content=query))

        # Step 6: Stream model generation
        t_model_start = time.perf_counter()
        first_token_time: Optional[float] = None
        full_tokens: List[str] = []

        try:
            stream_gen = self.gateway.stream_chat(
                messages=llm_messages,
                provider=routing.selected_provider,
                model=routing.selected_model,
            )

            for token in stream_gen:
                if first_token_time is None:
                    first_token_time = time.perf_counter()
                    model_ttft_ms = (first_token_time - t_model_start) * 1000
                    e2e_ttft_ms = (first_token_time - t_req_start) * 1000

                full_tokens.append(token)
                yield f"data: {json.dumps({'event': 'token', 'token': token})}\n\n"

        except Exception as e:
            logger.error(f"Stream error: {e}", exc_info=True)
            yield f"data: {json.dumps({'event': 'error', 'error': str(e)})}\n\n"
            return

        complete_answer = "".join(full_tokens).strip()
        t_done = time.perf_counter()
        total_latency_ms = (t_done - t_req_start) * 1000
        model_ttft_ms = ((first_token_time - t_model_start) * 1000) if first_token_time else total_latency_ms
        e2e_ttft_ms = ((first_token_time - t_req_start) * 1000) if first_token_time else total_latency_ms

        # Step 7: Citations & Verification
        citations = self._extract_citations(complete_answer, lookup) if lookup else []
        citations_data = [c.model_dump() for c in citations]
        if citations_data:
            yield f"data: {json.dumps({'event': 'citations', 'data': citations_data})}\n\n"

        verification_data = None
        if verify_grounding and retrieved_chunks:
            ver_res = self.verifier.verify(complete_answer, retrieved_chunks)
            verification_data = ver_res.model_dump()
            yield f"data: {json.dumps({'event': 'verification', 'data': verification_data})}\n\n"

        # Step 8: Store assistant response in persistent DB
        meta = {
            "model_ttft_ms": round(model_ttft_ms, 2),
            "e2e_ttft_ms": round(e2e_ttft_ms, 2),
            "retrieval_ms": round(retrieval_ms, 2),
            "total_latency_ms": round(total_latency_ms, 2),
            "provider": routing.selected_provider.value,
            "model": routing.selected_model,
            "cache_hit": False,
        }
        self.repo.add_message(
            conversation_id=conversation_id,
            role="assistant",
            content=complete_answer,
            citations=citations_data,
            metadata=meta,
        )

        # Step 9: Store in Response Cache if eligible (User-scoped)
        self.cache.set(
            query=query,
            model=routing.selected_model,
            answer=complete_answer,
            citations=citations_data,
            verification=verification_data,
            metadata=meta,
            user_id=user_id,
            use_retrieval=bool(retrieved_chunks),
        )

        # Step 10: Log Telemetry
        prompt_tokens = sum(len(m.content.split()) for m in llm_messages)
        completion_tokens = len(complete_answer.split())
        self.repo.log_telemetry(
            conversation_id=conversation_id,
            user_id=user_id,
            request_type=routing.task_type.value,
            provider=routing.selected_provider.value,
            model=routing.selected_model,
            cache_hit=False,
            ttft_ms=round(model_ttft_ms, 2),
            total_latency_ms=round(total_latency_ms, 2),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

        # Step 11: Final done event
        tokens_per_sec = round(completion_tokens / ((t_done - t_model_start) or 0.001), 1)
        yield f"data: {json.dumps({'event': 'done', 'cache_hit': False, 'model_ttft_ms': round(model_ttft_ms, 2), 'e2e_ttft_ms': round(e2e_ttft_ms, 2), 'total_latency_ms': round(total_latency_ms, 2), 'tokens_per_sec': tokens_per_sec})}\n\n"


def get_chat_service() -> UnifiedChatService:
    """Retrieve singleton UnifiedChatService instance."""
    if UnifiedChatService._instance is None:
        UnifiedChatService._instance = UnifiedChatService()
    return UnifiedChatService._instance
