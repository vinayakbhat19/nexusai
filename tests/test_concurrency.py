"""Concurrency test verifying non-blocking async request streaming across > 40 concurrent clients."""

import asyncio
import time
import uuid
import pytest
import httpx

from nexusai.api.app import create_app
from nexusai.config import reset_settings
from nexusai.embeddings import MockEmbeddings
from nexusai.models.providers import MockLLM, ModelGateway
from nexusai.retrieval import QdrantVectorStore
from nexusai.schemas import ModelProvider


def test_200_concurrent_streams_overlap(monkeypatch):
    """Verify that 200 concurrent streaming requests overlap.

    Today (pre-Phase 2), synchronous def endpoints run inside AnyIO's 40-thread pool.
    With each request taking 0.5s, 200 requests are serialized into 5 sequential batches,
    taking >= 2.5 seconds.
    With async def endpoints and async stream_chat, all 200 requests overlap and finish in under 1.5 seconds.
    """
    monkeypatch.setenv("EMBEDDING_PROVIDER", "mock")
    reset_settings()

    async def mock_sleeping_stream(self, messages, model=None, **kwargs):
        await asyncio.sleep(0.5)
        yield "Concurrent response from Foxy."

    monkeypatch.setattr(MockLLM, "stream_chat", mock_sleeping_stream)

    async def _run():
        vstore = QdrantVectorStore(in_memory=True, embeddings=MockEmbeddings(dimension=64))
        app = create_app(vector_store=vstore)

        transport = httpx.ASGITransport(app=app)
        limits = httpx.Limits(max_keepalive_connections=250, max_connections=250)

        async with httpx.AsyncClient(transport=transport, limits=limits, timeout=30.0) as client:
            # Pre-register user and conversation
            test_email = f"concurrency_{uuid.uuid4().hex[:8]}@nexusai.local"
            reg_resp = await client.post(
                "http://test/api/auth/register",
                json={"email": test_email, "password": "password123", "name": "Concurrency Tester"},
            )
            assert reg_resp.status_code == 200
            user_id = reg_resp.json()["user"]["id"]
            token = reg_resp.json().get("token", "")
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

            from nexusai.auth.rate_limit import get_rate_limiter

            get_rate_limiter().set_user_override(user_id=user_id, requests_per_hour=1000, requests_per_day=10000)

            conv_resp = await client.post(
                "http://test/api/conversations",
                headers=headers,
                json={"title": "Concurrency Conversation"},
            )
            assert conv_resp.status_code == 200
            conv_id = conv_resp.json().get("id", "")

            async def fetch_stream():
                payload = {
                    "conversation_id": conv_id,
                    "query": "Hello Foxy concurrency",
                    "preferred_provider": "mock",
                }
                async with client.stream(
                    "POST",
                    "http://test/api/chat/stream",
                    headers=headers,
                    json=payload,
                ) as response:
                    assert response.status_code == 200
                    lines = []
                    async for line in response.aiter_lines():
                        if line:
                            lines.append(line)
                    return len(lines)

            t_start = time.perf_counter()
            results = await asyncio.gather(*[fetch_stream() for _ in range(200)])
            elapsed = time.perf_counter() - t_start

            assert len(results) == 200
            assert elapsed < 1.5, f"Expected 200 concurrent streams to complete in < 1.5s, but took {elapsed:.2f}s (blocked by 40-thread ceiling)"

    asyncio.run(_run())
