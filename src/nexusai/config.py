"""Centralized configuration for NexusAI using Pydantic Settings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application-wide settings with environment variable overrides and validation."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # General Application
    app_name: str = Field(default="NexusAI", description="Application name")
    environment: str = Field(default="development", description="Runtime environment")
    debug: bool = Field(default=False, description="Enable debug logging and diagnostics")
    log_level: str = Field(default="INFO", description="Logging level")
    data_dir: Path = Field(default=Path("./data"), description="Base directory for data storage")
    db_path: Path = Field(
        default=Path("./data/nexusai.db"), description="SQLite database path for conversations & cache"
    )
    database_url: Optional[str] = Field(
        default=None, description="Optional PostgreSQL connection URL (e.g. postgresql://user:pass@localhost:5432/nexusai)"
    )
    admin_api_key: str = Field(default="nexus-admin-secret-2026", description="Access-controlled admin API key")
    admin_email: Optional[str] = Field(default=None, description="Optional bootstrap administrator email")
    admin_password: Optional[str] = Field(default=None, description="Optional bootstrap administrator password")
    admin_name: str = Field(default="System Administrator", description="Bootstrap administrator display name")
    jwt_secret: str = Field(
        default="nexus-jwt-secret-key-super-secure-production-2026",
        description="Secret key for signing authentication JWT tokens",
    )
    jwt_algorithm: str = Field(default="HS256", description="JWT signing algorithm")
    jwt_expiration_minutes: int = Field(default=60 * 24 * 7, description="JWT token validity in minutes (7 days)")
    enable_response_cache: bool = Field(default=True, description="Enable intelligent response caching")
    cache_ttl_seconds: int = Field(default=3600, description="Cache entry TTL in seconds")
    redis_url: str = Field(default="redis://localhost:6379/0", description="Redis connection URL for response cache and shared state")
    context_window_messages: int = Field(
        default=10, description="Maximum number of recent messages considered in conversational memory"
    )
    context_token_budget: int = Field(
        default=8192, ge=512, le=128000, description="Token budget for assembled conversational context"
    )

    # Vector Storage & Search
    vector_store_backend: str = Field(default="qdrant", description="Vector store backend ('qdrant' or 'in_memory')")
    vector_store_path: Path = Field(default=Path("./data/qdrant"), description="Persistent vector store path")
    qdrant_url: Optional[str] = Field(default=None, description="Qdrant server URL (e.g. http://localhost:6333)")
    qdrant_api_key: Optional[str] = Field(default=None, description="Optional Qdrant API key")
    collection_name: str = Field(default="nexusai_documents", description="Qdrant collection name")
    similarity_top_k: int = Field(default=5, ge=1, le=50, description="Top-k retrieved passages")
    similarity_threshold: float = Field(default=0.4, ge=0.0, le=1.0, description="Minimum similarity score")
    hybrid_alpha: float = Field(
        default=0.6, ge=0.0, le=1.0, description="Weight for dense retrieval in hybrid search (1-alpha for BM25)"
    )
    rrf_k: int = Field(default=60, ge=1, description="Reciprocal Rank Fusion constant")
    enable_reranker: bool = Field(default=True, description="Whether to apply secondary reranking")
    reranker_max_candidates: int = Field(
        default=20, ge=1, le=100, description="Maximum candidate chunks passed into cross-encoder reranker"
    )
    default_temperature: float = Field(
        default=0.7, ge=0.0, le=2.0, description="Default LLM sampling temperature"
    )

    # Observability (Langfuse self-hosted tracing)
    langfuse_host: Optional[str] = Field(default=None, description="Self-hosted Langfuse server URL")
    langfuse_public_key: Optional[str] = Field(default=None, description="Langfuse project public key")
    langfuse_secret_key: Optional[str] = Field(default=None, description="Langfuse project secret key")

    # Document Ingestion & Chunking
    chunk_size: int = Field(default=500, ge=50, le=4000, description="Target chunk size in characters")
    chunk_overlap: int = Field(default=50, ge=0, le=1000, description="Chunk overlap in characters")
    max_file_size_mb: int = Field(default=25, ge=1, le=200, description="Maximum allowed file size in MB")
    supported_extensions: list[str] = Field(
        default=[
            ".pdf",
            ".txt",
            ".md",
            ".markdown",
            ".docx",
            ".csv",
            ".tsv",
            ".xlsx",
            ".xls",
            ".rtf",
            ".json",
            ".yaml",
            ".yml",
            ".xml",
            ".html",
            ".htm",
            ".log",
            ".py",
            ".ts",
            ".tsx",
            ".js",
            ".jsx",
            ".css",
            ".sql",
            ".sh",
            ".ini",
            ".toml",
            ".png",
            ".jpg",
            ".jpeg",
            ".webp",
            ".gif",
            ".bmp",
            ".tif",
            ".tiff",
            ".svg",
            ".mp3",
            ".wav",
            ".m4a",
            ".aac",
            ".ogg",
            ".flac",
            ".webm",
            ".opus",
            ".zip",
        ],
        description="Supported document extensions for ingestion",
    )
    enable_pdf_ocr: bool = Field(
        default=False,
        description="Enable OCR fallback on scanned PDF pages (disabled by default for fast LangChain extraction)",
    )

    # Embeddings
    embedding_provider: str = Field(default="local", description="Embedding provider ('local' or 'openai')")
    local_embedding_model: str = Field(default="BAAI/bge-small-en-v1.5", description="Local fastembed/hf model")
    embedding_dimension: int = Field(default=384, description="Embedding vector dimension")

    # LLM Providers & Keys
    ollama_base_url: str = Field(default="http://localhost:11434", description="Ollama API base URL")
    default_ollama_model: str = Field(default="llama3.1:8b", description="Default local Ollama model")
    gemini_api_key: Optional[str] = Field(default=None, description="Google Gemini API key")
    default_gemini_model: str = Field(default="gemini-3.1-flash-lite", description="Default Gemini model")
    openai_api_key: Optional[str] = Field(default=None, description="OpenAI API key")
    default_openai_model: str = Field(default="gpt-4o-mini", description="Default OpenAI model")
    openrouter_api_key: Optional[str] = Field(default=None, description="OpenRouter API key")
    openrouter_base_url: str = Field(default="https://openrouter.ai/api/v1", description="OpenRouter API base URL")
    default_openrouter_model: str = Field(
        default="meta-llama/llama-3.1-8b-instruct:free", description="Default OpenRouter model"
    )

    # Routing Defaults
    default_provider: str = Field(default="ollama", description="Default LLM provider")
    fallback_provider: Optional[str] = Field(default="mock", description="Fallback LLM provider if primary fails")
    routing_policy: str = Field(default="rule_based", description="Model routing policy")

    # Tool Execution Limits & Security
    allowed_repo_root: Path = Field(default=Path("."), description="Restricted root path for codebase search")
    allowed_data_dir: Path = Field(default=Path("./data"), description="Restricted directory for CSV tools")
    tool_timeout_seconds: int = Field(default=30, ge=1, le=120, description="Tool execution timeout in seconds")
    max_tool_iterations: int = Field(default=5, ge=1, le=15, description="Max agent loop tool iterations")

    # API & Frontend
    api_host: str = Field(default="0.0.0.0", description="FastAPI host")
    api_port: int = Field(default=8000, description="FastAPI port")
    cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:5173"], description="Allowed CORS origins"
    )

    def masked_dict(self) -> Dict[str, Any]:
        """Return configuration dictionary with sensitive API keys safely masked."""
        data = self.model_dump()
        for key in ["gemini_api_key", "openai_api_key", "openrouter_api_key", "jwt_secret", "admin_api_key", "admin_password", "qdrant_api_key", "database_url", "langfuse_public_key", "langfuse_secret_key"]:
            val = data.get(key)
            if val:
                if key == "database_url" and "@" in val:
                    parts = val.split("@")
                    prefix = parts[0].split("://")
                    scheme = prefix[0]
                    user = prefix[1].split(":")[0] if ":" in prefix[1] else prefix[1]
                    data[key] = f"{scheme}://{user}:***@{parts[1]}"
                else:
                    data[key] = f"{val[:3]}...{val[-3:]}" if len(val) > 6 else "***"
        return data

    @model_validator(mode="after")
    def validate_production_secrets(self) -> Settings:
        """Refuse to run in production if default secrets remain configured."""
        if self.environment.lower() == "production":
            insecure_defaults = {
                "jwt_secret": "nexus-jwt-secret-key-super-secure-production-2026",
                "admin_api_key": "nexus-admin-secret-2026",
            }
            for field_name, default_val in insecure_defaults.items():
                current_val = getattr(self, field_name)
                if current_val == default_val:
                    raise ValueError(
                        f"Insecure default secret for '{field_name}' is not permitted in production environment. "
                        "Set a secure random secret via environment variable or .env file."
                    )
        return self


@lru_cache()
def get_settings() -> Settings:
    """Retrieve cached global settings instance."""
    return Settings()


def reset_settings() -> Settings:
    """Clear settings cache and re-evaluate environment configuration."""
    get_settings.cache_clear()
    return get_settings()
