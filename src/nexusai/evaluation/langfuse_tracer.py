"""Self-hosted Langfuse trace reporter with safe no-op when unconfigured or offline."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from nexusai.config import get_settings

logger = logging.getLogger(__name__)


def record_langfuse_trace(
    *,
    name: str,
    user_id: str,
    conversation_id: str,
    query: str,
    answer: str,
    model: str,
    provider: str,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    latency_ms: float = 0.0,
    metadata: Optional[Dict[str, Any]] = None,
) -> bool:
    """Emit a self-hosted Langfuse generation trace if configured and installed.

    Returns True if a trace was emitted, False if tracing is disabled or unavailable.
    """
    settings = get_settings()
    if not (settings.langfuse_host and settings.langfuse_public_key and settings.langfuse_secret_key):
        return False

    try:
        from langfuse import Langfuse  # type: ignore

        client = Langfuse(
            host=settings.langfuse_host,
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
        )
        trace = client.trace(
            name=name,
            user_id=user_id,
            session_id=conversation_id,
            input={"query": query},
            output={"answer": answer},
            metadata=metadata or {},
        )
        trace.generation(
            name=f"{provider}:{model}",
            model=model,
            input=query,
            output=answer,
            usage={
                "input": prompt_tokens,
                "output": completion_tokens,
                "total": prompt_tokens + completion_tokens,
            },
            metadata={"latency_ms": latency_ms, "provider": provider},
        )
        client.flush()
        return True
    except Exception as e:
        logger.debug(f"Langfuse trace skipped: {e}")
        return False
