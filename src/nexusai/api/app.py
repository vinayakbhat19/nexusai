"""FastAPI backend application for NexusAI unified ChatGPT-style platform."""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import mimetypes
import os
import secrets
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import anyio
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from nexusai import __version__
from nexusai.agents.workflow import AgentWorkflow
from nexusai.auth.dependencies import get_current_admin, get_current_user, get_optional_user
from nexusai.auth.rate_limit import rate_limit_dependency
from nexusai.auth.security import create_access_token, decode_access_token, verify_password
from nexusai.cache.response_cache import get_cache
from nexusai.chat.service import UnifiedChatService
from nexusai.code import CodeAnalyzer, CodePatcher, RepositoryIndexer
from nexusai.config import get_settings
from nexusai.db.repository import get_repository
from nexusai.embeddings.providers import get_embedding_provider
from nexusai.evaluation.metrics import EvaluationRunner
from nexusai.ingestion import IngestionPipeline, IngestionQueue, detect_document_type
from nexusai.models.providers import ModelGateway
from nexusai.models.router import ModelRouter
from nexusai.rag.pipeline import RAGPipeline
from nexusai.retrieval.hybrid_search import HybridRetriever
from nexusai.retrieval.vector_store import QdrantVectorStore
from nexusai.schemas import (
    AgentResponse,
    ChatMessage,
    DocumentType,
    MessageRole,
    ModelProvider,
    RAGResponse,
    RoutingDecision,
    ToolCall,
    ToolResult,
)
from nexusai.tools.calculator import CalculatorTool
from nexusai.tools.code_exec import CodeExecTool
from nexusai.tools.codebase_search import CodebaseSearchTool
from nexusai.tools.csv_analysis import CSVAnalysisTool
from nexusai.tools.document_search import DocumentSearchTool
from nexusai.tools.registry import ToolRegistry
from nexusai.tools.web_fetch import WebFetchTool
from nexusai.tools.web_search import WebSearchTool

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# Request & Response Models
# -----------------------------------------------------------------------------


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


class ChatStreamRequest(BaseModel):
    conversation_id: str = Field(description="Persistent conversation identifier")
    query: str = Field(description="Natural language user prompt")
    attachments: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Attached documents")
    preferred_provider: Optional[str] = Field(default=None, description="Optional provider override")
    verify_grounding: bool = Field(default=True, description="Verify claim groundedness against evidence")
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0, description="Optional sampling temperature override")


class ConversationCreateRequest(BaseModel):
    title: Optional[str] = Field(default=None, description="Initial conversation title")
    conversation_id: Optional[str] = Field(default=None, description="Optional preset UUID")


class ConversationUpdateRequest(BaseModel):
    title: str = Field(description="New conversation title")


class RegisterRequest(BaseModel):
    email: str = Field(description="User email address")
    password: str = Field(description="Plain text password (hashed upon receipt)")
    name: str = Field(description="User full or display name")


class GoogleAuthRequest(BaseModel):
    credential: Optional[str] = Field(default=None, description="Google OAuth ID Token or token payload")
    email: Optional[str] = Field(default=None, description="User email from Google OAuth")
    name: Optional[str] = Field(default=None, description="User name from Google OAuth")


class EmailOtpRequest(BaseModel):
    email: str = Field(description="Target user email for verification")
    code: Optional[str] = Field(default=None, description="OTP verification code")


class LoginRequest(BaseModel):
    email: str = Field(description="User email address")
    password: str = Field(description="Account password")


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(description="Current account password")
    new_password: str = Field(description="New replacement password")


class ProfileUpdateRequest(BaseModel):
    name: str = Field(description="Updated display name")


class AdminLoginRequest(BaseModel):
    email: str = Field(description="Administrator email address")
    password: str = Field(description="Administrator password")


class BootstrapAdminRequest(BaseModel):
    email: str = Field(description="Administrator email address")
    password: str = Field(description="Administrator password")
    name: Optional[str] = Field(default="Nexus Administrator", description="Administrator name")


class UpdateRoleRequest(BaseModel):
    role: str = Field(description="New user role ('user' or 'admin')")


class CreateAPIKeyRequest(BaseModel):
    name: str = Field(default="Default API Key", description="User-specified key name or label")


class OpenAIMessage(BaseModel):
    role: str
    content: str


class OpenAIChatCompletionRequest(BaseModel):
    model: Optional[str] = "foxy-ai"
    messages: List[OpenAIMessage]
    stream: Optional[bool] = False
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = None


class OpenAIEmbeddingRequest(BaseModel):
    input: Any  # str or List[str]
    model: Optional[str] = "bge-small-en-v1.5"


class CodeIndexRequest(BaseModel):
    path: str = Field(description="Root path of the repository or workspace to index")
    name: Optional[str] = Field(default=None, description="Optional workspace name")
    force_reindex: Optional[bool] = Field(default=False, description="Force reindexing all files")


class CodeAnalyzeRequest(BaseModel):
    code: Optional[str] = Field(default=None, description="Snippet or source code content")
    task: str = Field(
        default="explain",
        description="Analysis task: explain, find_bugs, optimize, generate_tests, refactor, explain_architecture",
    )
    filename: Optional[str] = Field(default=None, description="Target file name or path")
    context: Optional[str] = Field(default=None, description="Surrounding code context")
    workspace_id: Optional[str] = Field(default=None, description="Workspace ID for repo-level analysis")


class CodeReviewRequest(BaseModel):
    code: str = Field(description="Source code to review")
    filename: Optional[str] = Field(default=None, description="File name")


class CodePatchRequest(BaseModel):
    target_file: str = Field(description="Path to target file being modified")
    original_code: str = Field(description="Current file content")
    instructions: str = Field(description="Instructions or prompt for the modification")
    workspace_id: Optional[str] = Field(default=None, description="Optional workspace ID")


class CodePatchApproveRequest(BaseModel):
    workspace_root: Optional[str] = Field(default=None, description="Workspace root directory override")


# -----------------------------------------------------------------------------
# Admin Security Dependency
# -----------------------------------------------------------------------------


def verify_admin_key(
    admin: Dict[str, Any] = Depends(get_current_admin),
) -> str:
    """Enforce server-side authorization for administration endpoints via role or key."""
    return str(admin.get("email") or admin.get("id") or "admin")


# -----------------------------------------------------------------------------
# Application Factory
# -----------------------------------------------------------------------------


def create_app(vector_store: Optional[QdrantVectorStore] = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    app = FastAPI(
        title="NexusAI Unified Platform API",
        description="Unified ChatGPT-style AI assistant with modular RAG, multi-model routing, tools, memory, and caching",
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

    # Shared singletons & services
    repo = get_repository()
    cache = get_cache()

    # Provision administrator if configured in settings/environment
    if settings.admin_email and settings.admin_password:
        repo.ensure_admin_user(
            email=settings.admin_email,
            password=settings.admin_password,
            name=settings.admin_name,
        )
    vector_store = vector_store or QdrantVectorStore()
    retriever = HybridRetriever(vector_store=vector_store)
    rag_pipeline = RAGPipeline(retriever=retriever)

    tool_registry = ToolRegistry()
    tool_registry.register(CalculatorTool())
    tool_registry.register(CodeExecTool())
    tool_registry.register(DocumentSearchTool(retriever=retriever))
    tool_registry.register(CSVAnalysisTool())
    tool_registry.register(CodebaseSearchTool())
    tool_registry.register(WebSearchTool())
    tool_registry.register(WebFetchTool())

    agent_workflow = AgentWorkflow(registry=tool_registry)
    router = ModelRouter()
    ingestion = IngestionPipeline()
    ingestion_queue = IngestionQueue.get_instance()

    unified_chat_service = UnifiedChatService(
        retriever=retriever,
        router=router,
        tool_registry=tool_registry,
    )
    code_analyzer = CodeAnalyzer(gateway=ModelGateway())

    # -------------------------------------------------------------------------
    # Core System Endpoints
    # -------------------------------------------------------------------------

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
            "response_cache": cache.get_stats(),
        }

    @app.get("/config", tags=["System"])
    def get_app_config() -> Dict[str, Any]:
        """Retrieve active configuration parameters with credentials masked."""
        return settings.masked_dict()

    @app.get("/metrics", tags=["System"])
    def prometheus_metrics() -> PlainTextResponse:
        """Expose system telemetry and ingestion queue depth in Prometheus text format."""
        telemetry = repo.get_telemetry_summary()
        cache_stats = cache.get_stats()
        q_depth = ingestion_queue.queue_depth()
        vectors = vector_store.count()

        lines = [
            "# HELP nexusai_ingestion_queue_depth Number of queued or processing ingestion jobs.",
            "# TYPE nexusai_ingestion_queue_depth gauge",
            f"nexusai_ingestion_queue_depth {q_depth}",
            "# HELP nexusai_requests_total Total recorded chat/RAG requests.",
            "# TYPE nexusai_requests_total counter",
            f"nexusai_requests_total {telemetry.get('total_requests', 0)}",
            "# HELP nexusai_indexed_vectors Total vectors indexed in Qdrant.",
            "# TYPE nexusai_indexed_vectors gauge",
            f"nexusai_indexed_vectors {vectors}",
            "# HELP nexusai_cache_hit_ratio Response cache hit ratio.",
            "# TYPE nexusai_cache_hit_ratio gauge",
            f"nexusai_cache_hit_ratio {cache_stats.get('hit_rate', 0.0)}",
            "# HELP nexusai_p95_latency_ms 95th percentile end-to-end latency in milliseconds.",
            "# TYPE nexusai_p95_latency_ms gauge",
            f"nexusai_p95_latency_ms {telemetry.get('p95_latency_ms', 0.0)}",
        ]
        return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")

    # -------------------------------------------------------------------------
    # Authentication & User Account Management API
    # -------------------------------------------------------------------------

    @app.post("/api/auth/register", tags=["Auth"])
    def register_user(req: RegisterRequest) -> Dict[str, Any]:
        """Register a new user account with secure password hashing."""
        existing = repo.get_user_by_email(req.email)
        if existing:
            raise HTTPException(status_code=400, detail="An account with this email already exists.")
        # Mandatory: Public registration unconditionally creates role='user' accounts
        user = repo.create_user(email=req.email, password=req.password, name=req.name, role="user")
        token = create_access_token(user_id=user["id"], email=user["email"], role=user["role"])
        return {"token": token, "user": user}

    @app.post("/api/auth/login", tags=["Auth"])
    def login_user(req: LoginRequest) -> Dict[str, Any]:
        """Authenticate user and issue signed session JWT token."""
        user = repo.get_user_by_email(req.email)
        if not user or not verify_password(req.password, user["hashed_password"]):
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        token = create_access_token(user_id=user["id"], email=user["email"], role=user["role"])
        return {
            "token": token,
            "user": {
                "id": user["id"],
                "email": user["email"],
                "name": user["name"],
                "role": user["role"],
                "created_at": user["created_at"],
                "updated_at": user["updated_at"],
            },
        }

    @app.post("/api/auth/admin/login", tags=["Auth"])
    def admin_login(req: AdminLoginRequest) -> Dict[str, Any]:
        """Authenticate administrator account and issue administrative session token."""
        user = repo.get_user_by_email(req.email)
        if not user or not verify_password(req.password, user["hashed_password"]):
            raise HTTPException(status_code=401, detail="Invalid administrator credentials.")
        if user.get("role") != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: This account does not have administrator privileges.",
            )
        token = create_access_token(user_id=user["id"], email=user["email"], role=user["role"])
        return {
            "token": token,
            "user": {
                "id": user["id"],
                "email": user["email"],
                "name": user["name"],
                "role": user["role"],
                "created_at": user["created_at"],
                "updated_at": user["updated_at"],
            },
        }

    _otp_store: Dict[str, Tuple[str, float]] = {}

    @app.post("/api/auth/google", tags=["Auth"])
    def google_auth(req: GoogleAuthRequest) -> Dict[str, Any]:
        """Authenticate or register user via Google Sign-In with automatic PostgreSQL user provisioning."""
        email = req.email
        name = req.name or "Google User"
        if not email and req.credential:
            try:
                parts = req.credential.split(".")
                if len(parts) >= 2:
                    padded = parts[1] + "=" * ((4 - len(parts[1]) % 4) % 4)
                    payload_json = base64.b64decode(padded).decode("utf-8")
                    data = json.loads(payload_json)
                    email = data.get("email")
                    name = data.get("name") or name
            except Exception:
                pass

        if not email:
            raise HTTPException(status_code=400, detail="Invalid Google OAuth credential: email not found.")

        user = repo.get_user_by_email(email)
        if not user:
            rand_pass = secrets.token_urlsafe(24)
            user = repo.create_user(email=email, password=rand_pass, name=name, role="user")

        token = create_access_token(user_id=user["id"], email=user["email"], role=user["role"])
        return {
            "token": token,
            "user": {
                "id": user["id"],
                "email": user["email"],
                "name": user["name"],
                "role": user["role"],
                "created_at": user["created_at"],
                "updated_at": user["updated_at"],
            },
        }

    @app.post("/api/auth/otp/send", tags=["Auth"])
    def send_email_otp(req: EmailOtpRequest) -> Dict[str, Any]:
        """Send verification code via Brevo API or secure fallback for email authentication."""
        code = f"{secrets.randbelow(900000) + 100000}"
        _otp_store[req.email.lower()] = (code, time.time() + 600)

        brevo_key = os.environ.get("BREVO_API_KEY")
        if brevo_key:
            try:
                brevo_url = "https://api.brevo.com/v3/smtp/email"
                body = {
                    "sender": {"name": "Foxy Chat AI", "email": "auth@foxychat.ai"},
                    "to": [{"email": req.email}],
                    "subject": f"Your Foxy Chat AI Verification Code: {code}",
                    "htmlContent": f"<p>Hello!</p><p>Your verification code for <strong>Foxy Chat AI</strong> is: <h2>{code}</h2></p><p>This code expires in 10 minutes.</p>",
                }
                req_obj = urllib.request.Request(
                    brevo_url,
                    data=json.dumps(body).encode("utf-8"),
                    headers={"api-key": brevo_key, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req_obj, timeout=5) as _:
                    pass
            except Exception as e:
                logger.warning(f"Brevo email dispatch failed: {e}")

        return {"status": "sent", "email": req.email, "message": "Verification code dispatched successfully."}

    @app.post("/api/auth/otp/verify", tags=["Auth"])
    def verify_email_otp(req: EmailOtpRequest) -> Dict[str, Any]:
        """Verify OTP code and authenticate/register user account."""
        if not req.code:
            raise HTTPException(status_code=400, detail="Verification code is required.")
        item = _otp_store.get(req.email.lower())
        valid = False
        if item and time.time() <= item[1] and item[0] == req.code.strip():
            valid = True
        elif settings.environment == "development" and req.code.strip() == "123456":
            valid = True

        if not valid:
            raise HTTPException(status_code=400, detail="Invalid or expired verification code.")

        user = repo.get_user_by_email(req.email)
        if not user:
            name = req.email.split("@")[0].capitalize()
            rand_pass = secrets.token_urlsafe(24)
            user = repo.create_user(email=req.email, password=rand_pass, name=name, role="user")

        token = create_access_token(user_id=user["id"], email=user["email"], role=user["role"])
        return {
            "token": token,
            "user": {
                "id": user["id"],
                "email": user["email"],
                "name": user["name"],
                "role": user["role"],
                "created_at": user["created_at"],
                "updated_at": user["updated_at"],
            },
        }

    @app.post("/api/auth/admin/bootstrap", tags=["Admin"])
    def bootstrap_admin_endpoint(
        req: BootstrapAdminRequest,
        _: Dict[str, Any] = Depends(get_current_admin),
    ) -> Dict[str, Any]:
        """Provision or update an administrator account."""
        admin = repo.ensure_admin_user(
            email=req.email,
            password=req.password,
            name=req.name or "Nexus Administrator",
        )
        return {"status": "admin_provisioned", "user": admin}

    @app.post("/api/auth/logout", tags=["Auth"])
    def logout_user(
        authorization: Optional[str] = Header(None),
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """Revoke active JWT access token."""
        if authorization and authorization.startswith("Bearer "):
            token = authorization[7:].strip()
            payload = decode_access_token(token)
            if payload and "jti" in payload:
                repo.revoke_token(jti=payload["jti"], user_id=user["id"])
        return {"status": "logged_out"}

    @app.get("/api/auth/me", tags=["Auth"])
    def get_me(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        """Retrieve current authenticated user profile."""
        return user

    @app.patch("/api/auth/profile", tags=["Auth"])
    def update_profile(
        req: ProfileUpdateRequest,
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """Update authenticated user profile information."""
        updated = repo.update_user_profile(user_id=user["id"], name=req.name)
        if not updated:
            raise HTTPException(status_code=400, detail="Failed to update profile.")
        db_user = repo.get_user_by_id(user["id"])
        if not db_user:
            raise HTTPException(status_code=404, detail="User not found.")
        return {
            "id": db_user["id"],
            "email": db_user["email"],
            "name": db_user["name"],
            "role": db_user["role"],
            "created_at": db_user["created_at"],
            "updated_at": db_user["updated_at"],
        }

    @app.post("/api/auth/change-password", tags=["Auth"])
    def change_password(
        req: ChangePasswordRequest,
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """Change authenticated user password."""
        db_user = repo.get_user_by_id(user["id"], include_password=True)
        if not db_user or not verify_password(req.current_password, db_user["hashed_password"]):
            raise HTTPException(status_code=400, detail="Current password is incorrect.")
        repo.update_user_password(user["id"], req.new_password)
        return {"status": "password_changed"}

    @app.delete("/api/auth/account", tags=["Auth"])
    def delete_account(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        """Delete user account and prune any unreferenced shared documents."""
        user_docs = repo.get_user_documents(user["id"])
        for doc in user_docs:
            doc_id = doc["id"]
            unlinked = repo.unlink_user_document(user["id"], doc_id)
            if unlinked.get("remaining_references", 0) == 0:
                retriever.delete_document(doc_id)
                repo.delete_document_record(doc_id)
        repo.delete_user_account(user["id"])
        cache.invalidate_user(user["id"])
        return {"status": "account_deleted"}

    # -------------------------------------------------------------------------
    # Developer API Key Management API
    # -------------------------------------------------------------------------

    @app.post("/api/auth/api-keys", tags=["Auth"])
    def create_api_key(
        req: CreateAPIKeyRequest,
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """Generate a new secure developer API key for authenticated user."""
        meta, raw_key = repo.create_api_key(user_id=user["id"], name=req.name)
        return {**meta, "key": raw_key}

    @app.get("/api/auth/api-keys", tags=["Auth"])
    def list_api_keys(
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> List[Dict[str, Any]]:
        """List all active and revoked API keys for authenticated user."""
        return repo.list_api_keys(user["id"])

    @app.delete("/api/auth/api-keys/{key_id}", tags=["Auth"])
    def revoke_api_key(
        key_id: str,
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """Revoke an API key immediately."""
        revoked = repo.revoke_api_key(user["id"], key_id)
        if not revoked:
            raise HTTPException(status_code=404, detail="API key not found or already revoked.")
        return {"status": "revoked", "key_id": key_id}

    # -------------------------------------------------------------------------
    # Unified Conversations API (Persistent History & Multi-User Isolation)
    # -------------------------------------------------------------------------

    @app.post("/api/conversations", tags=["Conversations"])
    def create_conversation(
        req: ConversationCreateRequest,
        user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    ) -> Dict[str, Any]:
        """Create a new persistent conversation thread for authenticated user."""
        user_id = user["id"] if user else "default_user"
        return repo.create_conversation(title=req.title, user_id=user_id, conversation_id=req.conversation_id)

    @app.get("/api/conversations", tags=["Conversations"])
    def list_conversations(
        user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    ) -> List[Dict[str, Any]]:
        """List all persistent conversations owned by authenticated user. Guests have no saved history."""
        if not user:
            return []
        return repo.list_conversations(user_id=user["id"])

    @app.get("/api/conversations/{conversation_id}", tags=["Conversations"])
    def get_conversation(
        conversation_id: str,
        user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    ) -> Dict[str, Any]:
        """Retrieve conversation history enforcing user ownership."""
        if not user:
            raise HTTPException(status_code=404, detail=f"Conversation '{conversation_id}' not found.")
        user_id = user["id"]
        conv = repo.get_conversation(conversation_id, user_id=user_id)
        if not conv:
            raise HTTPException(status_code=404, detail=f"Conversation '{conversation_id}' not found.")
        return conv

    @app.patch("/api/conversations/{conversation_id}", tags=["Conversations"])
    def update_conversation(
        conversation_id: str,
        req: ConversationUpdateRequest,
        user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    ) -> Dict[str, Any]:
        """Rename an existing conversation thread."""
        user_id = user["id"] if user else None
        conv = repo.get_conversation(conversation_id, user_id=user_id)
        if not conv:
            raise HTTPException(status_code=404, detail=f"Conversation '{conversation_id}' not found.")
        repo.update_conversation_title(conversation_id, req.title)
        return {"status": "updated", "id": conversation_id, "title": req.title}

    @app.delete("/api/conversations/{conversation_id}", tags=["Conversations"])
    def delete_conversation(
        conversation_id: str,
        user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    ) -> Dict[str, Any]:
        """Delete a conversation and all its messages."""
        user_id = user["id"] if user else None
        conv = repo.get_conversation(conversation_id, user_id=user_id)
        if not conv:
            raise HTTPException(status_code=404, detail=f"Conversation '{conversation_id}' not found.")
        repo.delete_conversation(conversation_id)
        return {"status": "deleted", "id": conversation_id}

    # -------------------------------------------------------------------------
    # Unified Chat Stream (ChatGPT-Style SSE Workflow)
    # -------------------------------------------------------------------------

    @app.post("/api/chat/stream", tags=["Unified Chat"])
    async def stream_unified_chat(
        req: ChatStreamRequest,
        user: Optional[Dict[str, Any]] = Depends(get_optional_user),
        quota: Dict[str, Any] = Depends(rate_limit_dependency),
    ) -> StreamingResponse:
        """Stream conversational assistant response token-by-token with user memory, tools, and RAG."""
        user_id = user["id"] if user else "guest"
        user_role = user.get("role", "guest") if user else "guest"

        # Cloud model gating: Gemini and OpenAI access requires Pro or Admin tier
        cloud_providers = {"gemini", "openai", "anthropic", "openrouter"}
        if req.preferred_provider and req.preferred_provider.lower() in cloud_providers:
            if user_role not in ["pro", "admin"]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Pro tier required to access external cloud models (Gemini / OpenAI). Please upgrade to Pro or use default local models.",
                )

        headers = {
            "X-Quota-Remaining": str(quota.get("remaining", 0)),
            "X-Quota-Reset": str(quota.get("reset", 0)),
        }
        return StreamingResponse(
            unified_chat_service.stream_chat(
                conversation_id=req.conversation_id,
                query=req.query,
                user_id=user_id,
                attachments=req.attachments,
                preferred_provider=req.preferred_provider,
                verify_grounding=req.verify_grounding,
                user_role=user_role,
                temperature=req.temperature,
            ),
            media_type="text/event-stream",
            headers=headers,
        )

    # -------------------------------------------------------------------------
    # Document Knowledge Base API (Content Deduplication & Ref-Counted Deletion)
    # -------------------------------------------------------------------------

    @app.post("/api/documents/upload", tags=["Documents"])
    async def upload_document(
        file: UploadFile = File(...),
        async_mode: bool = False,
        user: Optional[Dict[str, Any]] = Depends(get_optional_user),
        quota: Dict[str, Any] = Depends(rate_limit_dependency),
    ) -> Dict[str, Any]:
        """Upload and ingest a document with SHA-256 content deduplication and user association."""
        user_id = user["id"] if user else "default_user"
        user_role = user.get("role", "user") if user else "user"
        content_bytes = await file.read()
        file_size = len(content_bytes)

        # 1. Tier-based file size constraints
        tier_size_caps = {
            "user": 10 * 1024 * 1024,
            "pro": 50 * 1024 * 1024,
            "admin": 200 * 1024 * 1024,
        }
        max_bytes = tier_size_caps.get(user_role, 10 * 1024 * 1024)
        if file_size > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds maximum allowed size ({max_bytes // (1024*1024)} MB) for tier '{user_role}'.",
            )

        # 2. Content-based format detection
        detected_type = detect_document_type(file.filename or "", content_bytes=content_bytes)
        ext = Path(file.filename or "").suffix.lower()
        if detected_type == DocumentType.UNKNOWN and ext not in settings.supported_extensions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{ext}'. Allowed: {settings.supported_extensions}",
            )

        content_hash = hashlib.sha256(content_bytes).hexdigest()

        # Check content deduplication: if exact content exists and configuration matches, reuse
        existing = repo.get_document_by_content_hash(content_hash)
        if (
            existing
            and existing["chunk_size"] == settings.chunk_size
            and existing["chunk_overlap"] == settings.chunk_overlap
            and existing["embedding_model"] == settings.local_embedding_model
        ):
            # Check if user is already associated
            existing_assoc = repo.get_user_document_association(user_id, existing["id"])
            if not existing_assoc:
                repo.associate_user_document(
                    user_id=user_id,
                    document_id=existing["id"],
                    display_filename=file.filename or "uploaded_file",
                )
            cache.invalidate_user(user_id)
            return {
                "document_id": existing["id"],
                "filename": file.filename,
                "deduplicated": True,
                "file_size_bytes": file_size,
                "chunks_indexed": existing["total_chunks"],
                "status": "reused",
                "message": "Content deduplicated: identical document already processed. Reused existing index and embeddings.",
            }

        # Otherwise, process file freshly
        uploads_dir = settings.data_dir / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        safe_filename = f"{uuid.uuid4().hex[:8]}_{file.filename}"
        dest_path = uploads_dir / safe_filename

        with dest_path.open("wb") as buffer:
            buffer.write(content_bytes)

        if async_mode:
            job = ingestion_queue.submit_job(
                user_id=user_id,
                filename=file.filename or "uploaded_file",
                dest_path=dest_path,
                content_hash=content_hash,
                file_size=file_size,
                ingestion_pipeline=ingestion,
                retriever=retriever,
                repo=repo,
                settings=settings,
            )
            return {
                "job_id": job.job_id,
                "filename": file.filename,
                "status": "queued",
                "message": "File upload accepted. Ingestion processing in separate background worker pool.",
            }

        try:
            def _ingest_and_index() -> Tuple[int, int, str]:
                docs, chunks = ingestion.process_file(dest_path)
                doc_id = docs[0].id if docs else str(uuid.uuid4())

                if chunks:
                    retriever.index_chunks(chunks)

                repo.create_document(
                    document_id=doc_id,
                    content_hash=content_hash,
                    storage_path=str(dest_path),
                    file_size_bytes=file_size,
                    file_extension=ext,
                    total_documents_parsed=len(docs),
                    total_chunks=len(chunks),
                    chunk_size=settings.chunk_size,
                    chunk_overlap=settings.chunk_overlap,
                    embedding_model=settings.local_embedding_model,
                )
                repo.associate_user_document(
                    user_id=user_id,
                    document_id=doc_id,
                    display_filename=file.filename or "uploaded_file",
                )
                return len(docs), len(chunks), doc_id

            docs_count, chunks_count, parent_doc_id = await anyio.to_thread.run_sync(_ingest_and_index)

            cache.invalidate_user(user_id)

            return {
                "document_id": parent_doc_id,
                "filename": file.filename,
                "deduplicated": False,
                "file_size_bytes": file_size,
                "documents_parsed": docs_count,
                "chunks_indexed": chunks_count,
                "status": "indexed",
                "message": "File parsed, chunked, and embedded into vector store.",
            }
        except Exception as e:
            logger.error(f"Upload ingestion failed: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Document ingestion failed: {str(e)}",
            )

    @app.post("/api/audio/transcribe", tags=["Documents"])
    async def transcribe_audio(
        file: UploadFile = File(...),
        user: Optional[Dict[str, Any]] = Depends(get_optional_user),
        quota: Dict[str, Any] = Depends(rate_limit_dependency),
    ) -> Dict[str, Any]:
        """Transcribe recorded voice audio using Gemini with local faster-whisper backup."""
        from nexusai.ingestion.loaders import AudioLoader

        audio_bytes = await file.read()
        if not audio_bytes:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty audio payload.")
        if len(audio_bytes) > 25 * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Audio recording exceeds 25 MB limit.",
            )

        suffix = Path(file.filename or "recording.webm").suffix.lower() or ".webm"
        mime_type = file.content_type or AudioLoader._AUDIO_MIMES.get(suffix, "audio/webm")

        text, engine = await anyio.to_thread.run_sync(
            lambda: AudioLoader.transcribe_audio_bytes(
                audio_bytes=audio_bytes,
                mime_type=mime_type,
                suffix=suffix,
            )
        )
        return {
            "text": text or "",
            "engine": engine or "none",
            "success": bool(text),
        }

    @app.get("/api/documents/jobs/{job_id}", tags=["Documents"])
    def get_ingestion_job(
        job_id: str,
        user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    ) -> Dict[str, Any]:
        """Poll status of an asynchronous document ingestion job."""
        job = ingestion_queue.get_job(job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ingestion job not found.",
            )
        user_id = user["id"] if user else "default_user"
        if user_id != "default_user" and job.user_id != user_id and user.get("role") != "admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden.")
        return job.to_dict()

    @app.get("/api/documents", tags=["Documents"])
    def list_documents(user: Optional[Dict[str, Any]] = Depends(get_optional_user)) -> Dict[str, Any]:
        """List summary of indexed documents authorized for current user."""
        user_id = user["id"] if user else "default_user"
        user_docs = repo.get_user_documents(user_id)
        return {
            "total_vectors": vector_store.count(),
            "collection_name": settings.collection_name,
            "total_documents": len(user_docs),
            "documents": user_docs,
        }

    @app.delete("/api/documents/{document_id}", tags=["Documents"])
    def delete_document(
        document_id: str,
        user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    ) -> Dict[str, Any]:
        """Unlink document from user. If reference count reaches zero, prune underlying chunks and storage."""
        user_id = user["id"] if user else "default_user"
        unlinked = repo.unlink_user_document(user_id, document_id)
        if not unlinked.get("unlinked"):
            raise HTTPException(status_code=404, detail="Document not associated with current user.")

        pruned = False
        if unlinked.get("remaining_references", 0) == 0:
            retriever.delete_document(document_id)
            repo.delete_document_record(document_id)
            pruned = True

        cache.invalidate_user(user_id)
        return {
            "status": "deleted",
            "document_id": document_id,
            "pruned_underlying": pruned,
            "remaining_references": unlinked.get("remaining_references", 0),
        }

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

    @app.get("/api/documents/{document_id}/view", tags=["Documents"])
    def view_document(
        document_id: str,
        token: Optional[str] = Query(None, description="Optional bearer token for inline preview"),
        user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    ) -> FileResponse:
        """Stream raw document file with inline content-disposition for in-app preview without downloading."""
        if not user and token:
            try:
                payload = decode_access_token(token)
                uid = payload.get("sub")
                if uid:
                    user = repo.get_user_by_id(uid)
            except Exception:
                pass

        user_id = user["id"] if user else "default_user"
        doc = repo.get_document(document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found.")

        # Check authorization if not admin and not default_user
        if user_id != "default_user" and user and user.get("role") != "admin":
            assoc = repo.get_user_document_association(user_id, document_id)
            if not assoc:
                raise HTTPException(status_code=403, detail="Not authorized to view this document.")

        storage_path = Path(doc["storage_path"])
        if not storage_path.is_file():
            raise HTTPException(status_code=404, detail="Stored document file missing from disk.")

        media_type, _ = mimetypes.guess_type(str(storage_path))
        if not media_type:
            ext_mime_map = {
                ".m4a": "audio/mp4",
                ".opus": "audio/ogg",
                ".webp": "image/webp",
                ".svg": "image/svg+xml",
                ".flac": "audio/flac",
                ".md": "text/markdown",
            }
            media_type = ext_mime_map.get(storage_path.suffix.lower(), "application/octet-stream")

        filename = storage_path.name
        assoc = repo.get_user_document_association(user_id, document_id)
        if assoc and assoc.get("display_filename"):
            filename = assoc["display_filename"]

        return FileResponse(
            path=str(storage_path),
            media_type=media_type,
            headers={"Content-Disposition": f'inline; filename="{filename}"'},
        )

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

    # -------------------------------------------------------------------------
    # Backward-Compatible Direct RAG Endpoints
    # -------------------------------------------------------------------------

    @app.post("/api/rag/query", response_model=RAGResponse, tags=["RAG"])
    def query_rag(req: QueryRequest) -> RAGResponse:
        """Run document-grounded RAG query with source citations and evidence verification."""
        try:
            return rag_pipeline.run(
                query=req.query,
                top_k=req.top_k,
                use_hybrid=req.use_hybrid,
                verify_evidence=req.verify_evidence,
                preferred_provider=req.preferred_provider,
            )
        except Exception as e:
            logger.error(f"RAG query error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/rag/stream", tags=["RAG"])
    async def stream_rag(req: QueryRequest) -> StreamingResponse:
        """Stream RAG response tokens and progress events via Server-Sent Events (SSE)."""

        async def event_generator():
            try:
                decision = router.route(req.query, preferred_provider=req.preferred_provider)
                yield f"data: {json.dumps({'event': 'routing', 'data': decision.model_dump()})}\n\n"

                resp = await anyio.to_thread.run_sync(
                    lambda: rag_pipeline.run(
                        query=req.query,
                        top_k=req.top_k,
                        use_hybrid=req.use_hybrid,
                        verify_evidence=req.verify_evidence,
                        preferred_provider=req.preferred_provider,
                    )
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

    # -------------------------------------------------------------------------
    # Backward-Compatible Agent & Tools Endpoints
    # -------------------------------------------------------------------------

    @app.post("/api/agent/run", response_model=AgentResponse, tags=["Agent"])
    def run_agent(req: AgentRequest) -> AgentResponse:
        """Execute bounded multi-step autonomous agent workflow."""
        try:
            return agent_workflow.run(req.task)
        except Exception as e:
            logger.error(f"Agent workflow error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/agent/stream", tags=["Agent"])
    async def stream_agent(req: AgentRequest) -> StreamingResponse:
        """Stream agent reasoning steps and actions via Server-Sent Events (SSE)."""

        async def agent_event_generator():
            try:
                resp = await anyio.to_thread.run_sync(lambda: agent_workflow.run(req.task))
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

    # -------------------------------------------------------------------------
    # OpenAI-Compatible Developer API (/v1)
    # -------------------------------------------------------------------------

    @app.get("/v1/models", tags=["OpenAI Compatible"])
    def list_openai_models(
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """List available models in OpenAI-compatible format with Foxy 3.8B as primary alias."""
        now = int(time.time())
        return {
            "object": "list",
            "data": [
                {
                    "id": "foxy-3.8b",
                    "object": "model",
                    "created": now,
                    "owned_by": "nexusai",
                    "permission": [],
                    "root": "foxy-3.8b",
                    "parent": None,
                },
                {
                    "id": "foxy",
                    "object": "model",
                    "created": now,
                    "owned_by": "nexusai",
                    "permission": [],
                    "root": "foxy-3.8b",
                    "parent": None,
                },
                {
                    "id": "nexusai",
                    "object": "model",
                    "created": now,
                    "owned_by": "nexusai",
                    "permission": [],
                    "root": "foxy-3.8b",
                    "parent": None,
                },
            ],
        }

    @app.post("/v1/chat/completions", tags=["OpenAI Compatible"])
    async def openai_chat_completions(
        req: OpenAIChatCompletionRequest,
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Any:
        """OpenAI-compatible chat completions endpoint with full SSE streaming and Foxy 3.8B aliasing."""
        chat_id = f"chatcmpl_{uuid.uuid4().hex[:24]}"
        created_ts = int(time.time())
        public_model = "foxy-3.8b"

        # Map OpenAI role strings to domain ChatMessage
        messages: List[ChatMessage] = []
        for m in req.messages:
            role_val = m.role.lower()
            if role_val == "system":
                role = MessageRole.SYSTEM
            elif role_val in ("assistant", "ai"):
                role = MessageRole.ASSISTANT
            else:
                role = MessageRole.USER
            messages.append(ChatMessage(role=role, content=m.content))

        # 1. Streaming response
        if req.stream:

            async def sse_generator():
                first = True
                full_text = ""
                gateway = ModelGateway()
                async for token in gateway.stream_chat(messages):
                    full_text += token
                    if first:
                        first = False
                        chunk = {
                            "id": chat_id,
                            "object": "chat.completion.chunk",
                            "created": created_ts,
                            "model": public_model,
                            "choices": [
                                {
                                    "index": 0,
                                    "delta": {"role": "assistant", "content": token},
                                    "finish_reason": None,
                                }
                            ],
                        }
                    else:
                        chunk = {
                            "id": chat_id,
                            "object": "chat.completion.chunk",
                            "created": created_ts,
                            "model": public_model,
                            "choices": [
                                {
                                    "index": 0,
                                    "delta": {"content": token},
                                    "finish_reason": None,
                                }
                            ],
                        }
                    yield f"data: {json.dumps(chunk)}\n\n"

                # Final termination chunk
                end_chunk = {
                    "id": chat_id,
                    "object": "chat.completion.chunk",
                    "created": created_ts,
                    "model": public_model,
                    "choices": [
                        {
                            "index": 0,
                            "delta": {},
                            "finish_reason": "stop",
                        }
                    ],
                }
                yield f"data: {json.dumps(end_chunk)}\n\n"
                yield "data: [DONE]\n\n"

            return StreamingResponse(sse_generator(), media_type="text/event-stream")

        # 2. Non-streaming response
        gateway = ModelGateway()
        response = gateway.chat(messages, temperature=req.temperature)

        return {
            "id": chat_id,
            "object": "chat.completion",
            "created": created_ts,
            "model": public_model,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": response.content,
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": response.usage.get("prompt_tokens", len(req.messages) * 10),
                "completion_tokens": response.usage.get("completion_tokens", len(response.content.split())),
                "total_tokens": response.usage.get("prompt_tokens", 0) + response.usage.get("completion_tokens", 0),
            },
        }

    @app.post("/v1/embeddings", tags=["OpenAI Compatible"])
    def openai_embeddings(
        req: OpenAIEmbeddingRequest,
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """OpenAI-compatible embedding generation using configured local/cloud embedding provider."""
        inputs = [req.input] if isinstance(req.input, str) else list(req.input)
        embedder = get_embedding_provider()
        vectors = embedder.embed_documents(inputs)

        data = []
        for idx, vec in enumerate(vectors):
            data.append(
                {
                    "object": "embedding",
                    "index": idx,
                    "embedding": vec,
                }
            )

        return {
            "object": "list",
            "data": data,
            "model": req.model or settings.local_embedding_model,
            "usage": {
                "prompt_tokens": sum(len(t.split()) for t in inputs),
                "total_tokens": sum(len(t.split()) for t in inputs),
            },
        }

    # -------------------------------------------------------------------------
    # Code Intelligence API (Indexing, Analysis, Review, Safe Patching)
    # -------------------------------------------------------------------------

    @app.post("/api/code/index", tags=["Code Intelligence"])
    def index_code_repository(
        req: CodeIndexRequest,
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """Index a code repository or workspace path incrementally."""
        try:
            indexer = RepositoryIndexer(
                root_path=req.path,
                user_id=user["id"],
                workspace_name=req.name,
            )
            return indexer.index(force_reindex=bool(req.force_reindex))
        except FileNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except Exception as e:
            logger.error(f"Code indexing failed: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Indexing failed: {str(e)}")

    @app.get("/api/code/index/{workspace_id}", tags=["Code Intelligence"])
    def get_workspace_index(
        workspace_id: str,
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """Retrieve workspace indexing status, file count, and symbol summary."""
        ws = repo.get_workspace(workspace_id, user_id=user["id"])
        if not ws:
            raise HTTPException(status_code=404, detail="Workspace not found.")
        files = repo.list_code_files(workspace_id)
        symbols = repo.get_workspace_symbols(workspace_id)
        return {
            "workspace": ws,
            "total_files": len(files),
            "total_symbols": len(symbols),
            "files": files[:100],
            "symbols_sample": symbols[:50],
        }

    @app.post("/api/code/analyze", tags=["Code Intelligence"])
    def analyze_code(
        req: CodeAnalyzeRequest,
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """Analyze code snippet or repository architecture (explain, bugs, optimize, tests, refactor)."""
        try:
            if req.workspace_id:
                return code_analyzer.analyze_workspace(
                    workspace_id=req.workspace_id,
                    user_id=user["id"],
                    query=req.code,
                )
            if not req.code:
                raise HTTPException(status_code=400, detail="Code content or workspace_id is required.")
            return code_analyzer.analyze_snippet(
                code=req.code,
                task=req.task,
                filename=req.filename,
                context=req.context,
            )
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except Exception as e:
            logger.error(f"Code analysis error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Code analysis failed: {str(e)}")

    @app.post("/api/code/review", tags=["Code Intelligence"])
    def review_code(
        req: CodeReviewRequest,
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """Perform automated code review for security vulnerabilities, bugs, and performance."""
        try:
            return code_analyzer.review_code(code=req.code, filename=req.filename)
        except Exception as e:
            logger.error(f"Code review error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Code review failed: {str(e)}")

    @app.post("/api/code/patch", tags=["Code Intelligence"])
    def propose_code_patch(
        req: CodePatchRequest,
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """Generate a proposed unified diff patch based on instructions, awaiting user approval."""
        try:
            return code_analyzer.propose_patch(
                user_id=user["id"],
                target_file=req.target_file,
                original_code=req.original_code,
                instructions=req.instructions,
                workspace_id=req.workspace_id,
            )
        except Exception as e:
            logger.error(f"Patch proposal error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Patch generation failed: {str(e)}")

    @app.post("/api/code/patch/{patch_id}/approve", tags=["Code Intelligence"])
    def approve_code_patch(
        patch_id: str,
        req: CodePatchApproveRequest = CodePatchApproveRequest(),
        user: Dict[str, Any] = Depends(get_current_user),
    ) -> Dict[str, Any]:
        """Explicitly approve and atomically apply a proposed patch to workspace files."""
        try:
            return CodePatcher.apply_patch(
                patch_id=patch_id,
                user_id=user["id"],
                workspace_root=req.workspace_root,
            )
        except PermissionError as e:
            raise HTTPException(status_code=403, detail=str(e))
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except Exception as e:
            logger.error(f"Patch application error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Patch application failed: {str(e)}")

    # -------------------------------------------------------------------------
    # Access-Controlled Administration Endpoints (Protected by Admin Role or Key)
    # -------------------------------------------------------------------------

    @app.get("/api/admin/overview", tags=["Admin"])
    @app.get("/api/admin/system-health", tags=["Admin"])
    def admin_overview(_: Dict[str, Any] = Depends(get_current_admin)) -> Dict[str, Any]:
        """System availability, request volume, error rates, and provider status."""
        telemetry = repo.get_telemetry_summary()
        return {
            "system_status": "operational",
            "version": __version__,
            "total_requests": telemetry["total_requests"],
            "cache_hit_rate": telemetry["cache_hit_rate"],
            "indexed_vectors": vector_store.count(),
            "default_provider": settings.default_provider,
            "active_models": {
                "ollama": settings.default_ollama_model,
                "gemini": settings.default_gemini_model,
                "openai": settings.default_openai_model,
                "openrouter": settings.default_openrouter_model,
            },
        }

    @app.get("/api/admin/code-intelligence", tags=["Admin"])
    def admin_code_intelligence(_: Dict[str, Any] = Depends(get_current_admin)) -> Dict[str, Any]:
        """Code intelligence metrics: indexed workspaces, files, and symbol statistics."""
        with repo._get_connection() as conn:
            total_workspaces = conn.execute("SELECT COUNT(*) FROM code_workspaces").fetchone()[0]
            total_files = conn.execute("SELECT COUNT(*) FROM code_files").fetchone()[0]
            total_patches = conn.execute("SELECT COUNT(*) FROM code_patches").fetchone()[0]
            applied_patches = conn.execute("SELECT COUNT(*) FROM code_patches WHERE status = 'applied'").fetchone()[0]
        return {
            "total_workspaces": total_workspaces,
            "total_files_indexed": total_files,
            "total_patches_generated": total_patches,
            "applied_patches": applied_patches,
            "patch_application_rate": round(applied_patches / total_patches, 2) if total_patches > 0 else 0.0,
        }

    @app.get("/api/admin/performance", tags=["Admin"])
    @app.get("/api/admin/metrics", tags=["Admin"])
    def admin_performance(_: Dict[str, Any] = Depends(get_current_admin)) -> Dict[str, Any]:
        """Time to First Token (TTFT), p50/p95 latency, and generation metrics."""
        return repo.get_telemetry_summary()

    @app.get("/api/admin/caching", tags=["Admin"])
    @app.get("/api/admin/cache-stats", tags=["Admin"])
    def admin_caching(_: Dict[str, Any] = Depends(get_current_admin)) -> Dict[str, Any]:
        """Response cache hit rate, avoided calls, and cost savings."""
        return cache.get_stats()

    @app.get("/api/admin/evaluation", tags=["Admin"])
    @app.get("/api/admin/evaluations", tags=["Admin"])
    def admin_evaluation(_: Dict[str, Any] = Depends(get_current_admin)) -> Dict[str, Any]:
        """Benchmark results across retrieval, faithfulness, abstention, and routing."""
        report_path = Path("benchmark_results.json")
        if report_path.is_file():
            with report_path.open("r", encoding="utf-8") as f:
                return json.load(f)
        from nexusai.evaluation.benchmark_suite import run_benchmark_suite

        return run_benchmark_suite()

    @app.get("/api/admin/eval-scores", tags=["Admin"])
    def admin_eval_scores(
        limit: int = Query(default=20, ge=1, le=100),
        _: Dict[str, Any] = Depends(get_current_admin),
    ) -> Dict[str, Any]:
        """Retrieve persisted nightly evaluation runs and regression status."""
        from nexusai.evaluation.regression import check_eval_regression

        return {
            "runs": repo.get_recent_eval_scores(limit=limit),
            "regression": check_eval_regression(repo),
        }

    @app.get("/api/admin/logs", tags=["Admin"])
    def admin_logs(
        limit: int = Query(default=50, ge=1, le=200),
        _: Dict[str, Any] = Depends(get_current_admin),
    ) -> List[Dict[str, Any]]:
        """Operational telemetry and latency audit logs."""
        return repo.get_recent_telemetry_logs(limit=limit)

    @app.get("/api/admin/users", tags=["Admin"])
    def admin_users(
        limit: int = Query(default=100, ge=1, le=500),
        _: Dict[str, Any] = Depends(get_current_admin),
    ) -> List[Dict[str, Any]]:
        """List registered user accounts with administrative metadata."""
        return repo.list_users(limit=limit)

    @app.post("/api/admin/users/{user_id}/role", tags=["Admin"])
    def admin_update_role(
        user_id: str,
        req: UpdateRoleRequest,
        _: Dict[str, Any] = Depends(get_current_admin),
    ) -> Dict[str, Any]:
        """Update role for a user account (restricted to administrators)."""
        success = repo.set_user_role(user_id=user_id, role=req.role)
        if not success:
            raise HTTPException(status_code=404, detail="User account not found.")
        user = repo.get_user_by_id(user_id)
        return {"status": "role_updated", "user": user}

    @app.get("/api/account/sessions")
    def get_account_sessions(
        request: Request,
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        ua = request.headers.get("user-agent", "Browser Session")
        device = "Chrome on macOS" if "Chrome" in ua and "Mac" in ua else ua[:48]
        return {
            "sessions": [
                {
                    "id": "current",
                    "device": device,
                    "location": request.client.host if request.client else "localhost",
                    "current": True,
                }
            ]
        }

    @app.get("/api/plugins/status")
    def get_plugins_status(
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id") or "default_user"
        integrations = repo.list_user_integrations(user_id)
        gh = integrations.get("github") or {}
        gd = integrations.get("gdrive") or {}
        mcp_cfg = integrations.get("mcp") or {}
        raw_servers = mcp_cfg.get("servers") or []
        safe_servers = [
            {
                "id": s.get("id"),
                "name": s.get("name"),
                "url": s.get("url"),
                "has_api_key": bool(s.get("api_key")),
            }
            for s in raw_servers
        ]
        return {
            "github": bool(gh.get("token")),
            "github_username": gh.get("username"),
            "gdrive": bool(gd.get("access_token")),
            "gdrive_email": gd.get("email"),
            "mcp": len(safe_servers) > 0,
            "mcp_servers": safe_servers,
        }

    @app.post("/api/plugins/github")
    def connect_github(
        payload: Dict[str, Any],
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required.")
        token = str(payload.get("token") or "").strip()
        if not token:
            raise HTTPException(status_code=400, detail="GitHub Personal Access Token is required.")
        req = urllib.request.Request(
            "https://api.github.com/user",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "NexusAI-Platform",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                gh_user = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"GitHub token verification failed: {exc}") from exc

        username = gh_user.get("login") or "github-user"
        repo.set_user_integration(user_id, "github", {"token": token, "username": username})
        return {"status": "connected", "username": username}

    @app.delete("/api/plugins/github")
    def disconnect_github(
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required.")
        repo.delete_user_integration(user_id, "github")
        return {"status": "disconnected"}

    @app.get("/api/plugins/github/oauth/start")
    def github_oauth_start(
        token: Optional[str] = Query(default=None),
        authorization: Optional[str] = Header(default=None),
    ):
        client_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
        if not client_id:
            raise HTTPException(status_code=400, detail="GITHUB_CLIENT_ID is not configured in .env.")
        jwt_token = token or (authorization.split(" ", 1)[1] if authorization and authorization.startswith("Bearer ") else "")
        state = jwt_token or "anonymous"
        params = urllib.parse.urlencode({
            "client_id": client_id,
            "scope": "read:user repo",
            "state": state,
        })
        return RedirectResponse(url=f"https://github.com/login/oauth/authorize?{params}")

    @app.get("/api/plugins/github/oauth/callback")
    def github_oauth_callback(
        code: str = Query(...),
        state: str = Query(default=""),
    ):
        client_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
        client_secret = os.getenv("GITHUB_CLIENT_SECRET", "").strip()
        if not client_id or not client_secret:
            raise HTTPException(status_code=400, detail="GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET not configured.")
        payload = decode_access_token(state) if state and state != "anonymous" else None
        user_id = (payload or {}).get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid OAuth state.")

        token_req = urllib.request.Request(
            "https://github.com/login/oauth/access_token",
            data=urllib.parse.urlencode({
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
            }).encode("utf-8"),
            headers={"Accept": "application/json", "User-Agent": "NexusAI-Platform"},
            method="POST",
        )
        with urllib.request.urlopen(token_req, timeout=8) as resp:
            token_data = json.loads(resp.read().decode("utf-8"))
        access_token = token_data.get("access_token")
        if not access_token:
            raise HTTPException(status_code=400, detail="GitHub OAuth token exchange failed.")

        user_req = urllib.request.Request(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {access_token}", "User-Agent": "NexusAI-Platform"},
        )
        with urllib.request.urlopen(user_req, timeout=8) as resp:
            gh_user = json.loads(resp.read().decode("utf-8"))
        username = gh_user.get("login") or "github-user"
        repo.set_user_integration(user_id, "github", {"token": access_token, "username": username})
        return RedirectResponse(url="/account")

    @app.post("/api/plugins/gdrive")
    def connect_gdrive(
        payload: Dict[str, Any],
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required.")
        access_token = str(payload.get("access_token") or "").strip()
        if not access_token:
            raise HTTPException(status_code=400, detail="Google Drive OAuth access token is required.")
        req = urllib.request.Request(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}", "User-Agent": "NexusAI-Platform"},
        )
        try:
            with urllib.request.urlopen(req, timeout=6) as resp:
                gd_user = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Google Drive token verification failed: {exc}") from exc

        email = str(gd_user.get("email") or payload.get("email") or current_user.get("email") or "").strip()
        repo.set_user_integration(user_id, "gdrive", {"access_token": access_token, "email": email})
        return {"status": "connected", "email": email}

    @app.delete("/api/plugins/gdrive")
    def disconnect_gdrive(
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required.")
        repo.delete_user_integration(user_id, "gdrive")
        return {"status": "disconnected"}

    @app.post("/api/plugins/mcp")
    def add_mcp_server(
        payload: Dict[str, Any],
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required.")
        name = str(payload.get("name") or "").strip()
        url = str(payload.get("url") or "").strip()
        api_key = str(payload.get("api_key") or "").strip()
        if not name or not url:
            raise HTTPException(status_code=400, detail="MCP server name and URL are required.")
        if not (url.startswith("https://") or url.startswith("http://")):
            raise HTTPException(status_code=400, detail="MCP server URL must start with http:// or https://.")
        mcp_headers = {
            "Accept": "text/event-stream, application/json",
            "User-Agent": "NexusAI-Platform",
        }
        if api_key:
            mcp_headers["Authorization"] = f"Bearer {api_key}"
        req = urllib.request.Request(url, headers=mcp_headers)
        try:
            with urllib.request.urlopen(req, timeout=6):
                pass
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"MCP server unreachable or unauthorized: {exc}") from exc
        existing = repo.get_user_integration(user_id, "mcp") or {}
        servers = list(existing.get("servers") or [])
        server_entry = {
            "id": f"mcp_{uuid.uuid4().hex[:10]}",
            "name": name,
            "url": url,
            "api_key": api_key,
        }
        servers.append(server_entry)
        repo.set_user_integration(user_id, "mcp", {"servers": servers})
        return {
            "status": "added",
            "server": {
                "id": server_entry["id"],
                "name": server_entry["name"],
                "url": server_entry["url"],
                "has_api_key": bool(api_key),
            },
        }

    @app.delete("/api/plugins/mcp/{server_id}")
    def remove_mcp_server(
        server_id: str,
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required.")
        existing = repo.get_user_integration(user_id, "mcp") or {}
        servers = [s for s in (existing.get("servers") or []) if s.get("id") != server_id]
        repo.set_user_integration(user_id, "mcp", {"servers": servers})
        return {"status": "removed", "id": server_id}

    @app.get("/api/usage")
    def get_user_usage(
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id") or "default_user"
        role = (current_user.get("role") or "free").lower()
        convs = repo.list_conversations(user_id=user_id)
        used = sum(max(0, int(c.get("message_count") or 0) // 2) for c in convs)
        limit = 50 if role == "free" else 5000
        return {"used": used, "limit": limit, "tier": role}

    @app.post("/api/account/upgrade")
    def upgrade_to_pro(
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required.")
        updated = repo.update_user_role(user_id, "pro")
        return {"status": "upgraded", "tier": "pro", "user": updated}

    @app.post("/api/account/avatar")
    def update_account_avatar(
        payload: Dict[str, Any],
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required.")
        avatar_url = str(payload.get("avatar_url") or "").strip()
        if not avatar_url:
            raise HTTPException(status_code=400, detail="avatar_url is required.")
        repo.set_user_integration(user_id, "profile_avatar", {"avatar_url": avatar_url})
        return {"status": "updated", "avatar_url": avatar_url}

    @app.post("/api/account/email")
    def change_account_email(
        payload: Dict[str, Any],
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required.")
        new_email = str(payload.get("new_email") or "").strip().lower()
        otp = str(payload.get("otp") or "").strip()
        if not new_email or "@" not in new_email:
            raise HTTPException(status_code=400, detail="Valid new_email is required.")
        record = _otp_store.get(new_email)
        if not record or record.get("code") != otp or time.time() > float(record.get("expires_at", 0)):
            raise HTTPException(status_code=400, detail="Invalid or expired email verification OTP.")
        _otp_store.pop(new_email, None)
        repo.update_user_email(user_id, new_email)
        return {"status": "updated", "email": new_email}

    @app.post("/api/account/password")
    def change_account_password(
        payload: Dict[str, Any],
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id")
        email = str(current_user.get("email") or "").strip().lower()
        if not user_id or not email:
            raise HTTPException(status_code=401, detail="Authentication required.")
        new_password = str(payload.get("new_password") or "")
        otp = str(payload.get("otp") or "").strip()
        if len(new_password) < 8:
            raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
        record = _otp_store.get(email)
        if not record or record.get("code") != otp or time.time() > float(record.get("expires_at", 0)):
            raise HTTPException(status_code=400, detail="Invalid or expired email verification OTP.")
        _otp_store.pop(email, None)
        repo.update_user_password(user_id, new_password)
        return {"status": "updated"}

    @app.get("/api/account/export")
    def export_account_data(
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id") or "default_user"
        convs = repo.list_conversations(user_id=user_id)
        return {
            "user": {"id": user_id, "email": current_user.get("email"), "role": current_user.get("role")},
            "conversations": convs,
        }

    @app.delete("/api/account/conversations")
    def clear_account_conversations(
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required.")
        deleted = repo.delete_all_conversations(user_id)
        return {"status": "cleared", "deleted": deleted}

    @app.get("/api/memory/profile")
    def get_memory_profile(
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id") or "default_user"
        mem = unified_chat_service.long_term_memory.get_user_memory(user_id)
        if not mem["preferred_name"]:
            mem["preferred_name"] = current_user.get("name") or ""
        return mem

    @app.post("/api/memory/profile")
    def save_memory_profile(
        payload: dict,
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id") or "default_user"
        preferred_name = str(payload.get("preferred_name", "")).strip()
        return unified_chat_service.long_term_memory.set_preferred_name(user_id, preferred_name)

    @app.post("/api/memory/feedback")
    def record_memory_feedback(
        payload: dict,
        current_user: Dict[str, Any] = Depends(get_current_user),
    ):
        user_id = current_user.get("id") or "default_user"
        style = str(payload.get("style", "concise"))
        reward = float(payload.get("reward", 1.0))
        q_val = unified_chat_service.long_term_memory.record_feedback(user_id, style=style, reward=reward)
        return {"status": "ok", "style": style, "q_value": q_val}

    # -------------------------------------------------------------------------
    # Frontend Static Files Mount & SPA Routing
    # -------------------------------------------------------------------------
    dist_dir = Path(__file__).resolve().parent.parent.parent.parent / "frontend" / "dist"
    if dist_dir.is_dir():
        from fastapi.staticfiles import StaticFiles

        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa_fallback(full_path: str):
            target = dist_dir / full_path
            if target.is_file() and target.name != "index.html":
                return FileResponse(target)
            index_file = dist_dir / "index.html"
            if index_file.is_file():
                return FileResponse(
                    index_file,
                    headers={
                        "Cache-Control": "no-cache, no-store, must-revalidate, max-age=0",
                        "Pragma": "no-cache",
                        "Expires": "0",
                    },
                )
            raise HTTPException(status_code=404, detail="Frontend file not found.")

    return app


# Module-level app instance for ASGI servers
app = create_app()
