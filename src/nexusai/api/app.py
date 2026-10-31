"""FastAPI backend application for NexusAI."""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from nexusai import __version__
from nexusai.agents.workflow import AgentWorkflow
from nexusai.config import get_settings
from nexusai.evaluation.metrics import EvaluationRunner
from nexusai.ingestion.pipeline import IngestionPipeline
from nexusai.models.router import ModelRouter
from nexusai.rag.pipeline import RAGPipeline
from nexusai.retrieval.hybrid_search import HybridRetriever
from nexusai.retrieval.vector_store import QdrantVectorStore
from nexusai.schemas import (
    AgentResponse,
    ModelProvider,
    RAGResponse,
    RoutingDecision,
    ToolCall,
    ToolResult,
)
from nexusai.tools.calculator import CalculatorTool
from nexusai.tools.codebase_search import CodebaseSearchTool
from nexusai.tools.csv_analysis import CSVAnalysisTool
from nexusai.tools.document_search import DocumentSearchTool
from nexusai.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


# Request Models
class QueryRequest(BaseModel):
    query: str = Field(description="The user's natural language question")
    top_k: Optional[int] = Field(default=None, ge=1, le=20)
    use_hybrid: bool = Field(default=True)
    verify_evidence: bool = Field(default=True)
    preferred_provider: Optional[ModelProvider] = None


class AgentRequest(BaseModel):
    task: str = Field(description="The multi-step research or reasoning task")
    max_iterations: Optional[int] = Field(default=5, ge=1, le=15)


class ToolExecutionRequest(BaseModel):
    name: str = Field(description="Tool identifier")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="Tool parameter values")


def create_app(vector_store: Optional[QdrantVectorStore] = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    app = FastAPI(
        title="NexusAI API",
        description="Multi-Model RAG, Intelligent Routing, and Tool-Calling Platform API",
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS configuration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Shared vector store and retriever instances
    vector_store = vector_store or QdrantVectorStore()
    retriever = HybridRetriever(vector_store=vector_store)
    rag_pipeline = RAGPipeline(retriever=retriever)

    tool_registry = ToolRegistry()
    tool_registry.register(CalculatorTool())
    tool_registry.register(DocumentSearchTool(retriever=retriever))
    tool_registry.register(CSVAnalysisTool())
    tool_registry.register(CodebaseSearchTool())

    agent_workflow = AgentWorkflow(registry=tool_registry)
    router = ModelRouter()
    ingestion = IngestionPipeline()

    @app.get("/health", tags=["System"])
    def health_check() -> Dict[str, Any]:
        """Health check reporting vector store index count and runtime configuration."""
        return {
            "status": "healthy",
            "version": __version__,
            "environment": settings.environment,
            "vector_store": {
                "backend": settings.vector_store_backend,
                "indexed_vectors": vector_store.count(),
            },
            "default_provider": settings.default_provider,
        }

    @app.get("/config", tags=["System"])
    def get_app_config() -> Dict[str, Any]:
        """Retrieve active configuration parameters with credentials masked."""
        return settings.masked_dict()

    @app.post("/api/documents/upload", tags=["Documents"])
    async def upload_document(file: UploadFile = File(...)) -> Dict[str, Any]:
        """Upload and ingest a document (.pdf, .txt, .md, .docx, .csv) into the vector store."""
        ext = Path(file.filename or "").suffix.lower()
        if ext not in settings.supported_extensions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{ext}'. Allowed: {settings.supported_extensions}",
            )

        uploads_dir = settings.data_dir / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        dest_path = uploads_dir / file.filename

        try:
            with dest_path.open("wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            docs, chunks = ingestion.process_file(dest_path)
            if chunks:
                retriever.index_chunks(chunks)

            return {
                "filename": file.filename,
                "file_size_bytes": dest_path.stat().st_size,
                "documents_parsed": len(docs),
                "chunks_indexed": len(chunks),
                "status": "indexed",
            }
        except Exception as e:
            logger.error(f"Upload ingestion failed: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Document ingestion failed: {str(e)}",
            )

    @app.get("/api/documents", tags=["Documents"])
    def list_documents() -> Dict[str, Any]:
        """List summary of indexed document corpus and distinct documents."""
        docs = vector_store.get_all_documents()
        return {
            "total_vectors": vector_store.count(),
            "collection_name": settings.collection_name,
            "total_documents": len(docs),
            "documents": docs,
        }

    @app.delete("/api/documents/{document_id}", tags=["Documents"])
    def delete_document(document_id: str) -> Dict[str, str]:
        """Delete an indexed document by its document ID from vector and keyword stores."""
        retriever.delete_document(document_id)
        return {"status": "deleted", "document_id": document_id}

    @app.get("/api/documents/{document_id}/chunks", tags=["Documents"])
    def get_document_chunks(document_id: str) -> List[Dict[str, Any]]:
        """Retrieve all individual indexed chunks for a specific document ID."""
        all_chunks = vector_store.get_all_chunks()
        doc_chunks = [
            c.model_dump()
            for c in all_chunks
            if c.document_id == document_id or c.metadata.get("parent_doc_id") == document_id
        ]
        return doc_chunks

    @app.get("/api/retrieval/explore", tags=["Retrieval"])
    def explore_retrieval(
        query: str = Query(..., description="Query to test retrieval for"),
        top_k: int = Query(default=5, ge=1, le=20),
        mode: str = Query(default="hybrid", description="Retrieval mode: 'dense', 'sparse', or 'hybrid'"),
    ) -> Dict[str, Any]:
        """Perform technical retrieval inspection returning chunks and scoring breakdown."""
        import time

        t0 = time.perf_counter()
        if mode == "dense":
            results = vector_store.search(query, top_k=top_k)
        elif mode == "sparse":
            results = retriever.bm25_index.search(query, top_k=top_k)
        else:
            results = retriever.retrieve(query, top_k=top_k, use_hybrid=True)
        latency_ms = (time.perf_counter() - t0) * 1000
        return {
            "query": query,
            "mode": mode,
            "top_k": top_k,
            "latency_ms": round(latency_ms, 2),
            "total_retrieved": len(results),
            "results": [r.model_dump() for r in results],
        }

    @app.post("/api/rag/query", response_model=RAGResponse, tags=["RAG"])
    def query_rag(req: QueryRequest) -> RAGResponse:
        """Run document-grounded RAG query with source citations and evidence verification."""
        try:
            response = rag_pipeline.run(
                query=req.query,
                top_k=req.top_k,
                use_hybrid=req.use_hybrid,
                verify_evidence=req.verify_evidence,
                preferred_provider=req.preferred_provider,
            )
            return response
        except Exception as e:
            logger.error(f"RAG query error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/rag/stream", tags=["RAG"])
    def stream_rag(req: QueryRequest) -> StreamingResponse:
        """Stream RAG response tokens and progress events via Server-Sent Events (SSE)."""

        def event_generator():
            try:
                decision = router.route(req.query, preferred_provider=req.preferred_provider)
                yield f"data: {json.dumps({'event': 'routing', 'data': decision.model_dump()})}\n\n"

                resp = rag_pipeline.run(
                    query=req.query,
                    top_k=req.top_k,
                    use_hybrid=req.use_hybrid,
                    verify_evidence=req.verify_evidence,
                    preferred_provider=req.preferred_provider,
                )

                words = resp.answer.split(" ")
                for i, w in enumerate(words):
                    token = w + (" " if i < len(words) - 1 else "")
                    yield f"data: {json.dumps({'event': 'token', 'token': token})}\n\n"

                yield f"data: {json.dumps({'event': 'citations', 'data': [c.model_dump() for c in resp.citations]})}\n\n"
                if resp.verification:
                    yield f"data: {json.dumps({'event': 'verification', 'data': resp.verification.model_dump()})}\n\n"

                yield f"data: {json.dumps({'event': 'done', 'latency_ms': resp.latency_ms, 'abstained': resp.abstained})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'event': 'error', 'error': str(e)})}\n\n"

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    @app.post("/api/agent/run", response_model=AgentResponse, tags=["Agent"])
    def run_agent(req: AgentRequest) -> AgentResponse:
        """Execute bounded multi-step autonomous agent workflow."""
        try:
            return agent_workflow.run(req.task)
        except Exception as e:
            logger.error(f"Agent workflow error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/agent/stream", tags=["Agent"])
    def stream_agent(req: AgentRequest) -> StreamingResponse:
        """Stream agent reasoning steps and actions via Server-Sent Events (SSE)."""

        def agent_event_generator():
            try:
                resp = agent_workflow.run(req.task)
                for step in resp.steps:
                    yield f"data: {json.dumps({'event': 'step', 'step': step.model_dump()})}\n\n"
                yield f"data: {json.dumps({'event': 'final', 'output': resp.output, 'metadata': resp.metadata})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'event': 'error', 'error': str(e)})}\n\n"

        return StreamingResponse(agent_event_generator(), media_type="text/event-stream")

    @app.get("/api/tools", tags=["Tools"])
    def list_tools() -> List[Dict[str, Any]]:
        """List all registered tools and their JSON schemas."""
        return tool_registry.to_schemas()

    @app.post("/api/tools/execute", response_model=ToolResult, tags=["Tools"])
    def execute_tool(req: ToolExecutionRequest) -> ToolResult:
        """Directly invoke a registered tool under application boundary control."""
        call = ToolCall(name=req.name, arguments=req.arguments)
        return tool_registry.execute(call)

    @app.get("/api/models/route", response_model=RoutingDecision, tags=["Models"])
    def route_query(task: str = Query(..., description="Task or prompt to analyze")) -> RoutingDecision:
        """Evaluate explainable model routing decision for a given query."""
        return router.route(task)

    @app.get("/api/eval", tags=["Evaluation"])
    def run_eval(top_k: int = Query(default=3, ge=1, le=10)) -> Dict[str, Any]:
        """Run repeatable benchmark evaluation and return performance report."""
        runner = EvaluationRunner(pipeline=rag_pipeline)
        report = runner.run_benchmark(k=top_k)
        return {
            "total_samples": report.total_samples,
            "mean_recall": report.mean_recall_at_k,
            "mean_precision": report.mean_precision_at_k,
            "abstention_accuracy": report.abstention_accuracy,
            "mean_faithfulness": report.mean_faithfulness,
            "mean_latency_ms": report.mean_latency_ms,
            "sample_details": report.sample_details,
        }

    @app.get("/api/benchmark/report", tags=["Evaluation"])
    def get_benchmark_report() -> Dict[str, Any]:
        """Retrieve the complete 11-dimension benchmark report from file or runner."""
        report_path = Path("benchmark_results.json")
        if report_path.is_file():
            try:
                with report_path.open("r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to read benchmark_results.json: {e}")

        from nexusai.evaluation.benchmark_suite import run_benchmark_suite

        return run_benchmark_suite(str(report_path))

    # Mount static frontend production build if available
    dist_dir = Path(__file__).resolve().parent.parent.parent.parent / "frontend" / "dist"
    if dist_dir.is_dir():
        from fastapi.staticfiles import StaticFiles

        app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="frontend")

    return app


# Module-level app instance for ASGI servers
app = create_app()
