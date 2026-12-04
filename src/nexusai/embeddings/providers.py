"""Embedding provider implementations including local FastEmbed and deterministic MockEmbeddings."""

from __future__ import annotations

import hashlib
import logging
import math
import re
import threading
from collections import OrderedDict
from typing import List, Optional

from nexusai.config import get_settings
from nexusai.embeddings.base import BaseEmbeddings

logger = logging.getLogger(__name__)


class MockEmbeddings(BaseEmbeddings):
    """Deterministic, bag-of-words feature hashed embedding model for tests and offline development."""

    def __init__(self, dimension: int = 384) -> None:
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    def _text_to_vector(self, text: str) -> List[float]:
        vec = [0.0] * self._dimension
        words = re.findall(r"\b\w+\b", text.lower())
        if not words:
            return [1.0 / math.sqrt(self._dimension)] * self._dimension

        for word in words:
            # Word token + character trigrams for subword morphological matching
            tokens = [word] + [word[i : i + 3] for i in range(len(word) - 2)]
            for tok in tokens:
                h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
                idx = h % self._dimension
                vec[idx] += 1.0

        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._text_to_vector(text) for text in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._text_to_vector(text)


class LocalEmbeddings(BaseEmbeddings):
    """Local, open-source embedding model powered by FastEmbed with automatic fallback."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        dimension: int = 384,
    ) -> None:
        settings = get_settings()
        self.model_name = model_name or settings.local_embedding_model
        self._dimension = dimension
        self._model = None
        self._fallback = MockEmbeddings(dimension=dimension)

        try:
            from fastembed import TextEmbedding

            # Attempt to initialize fastembed model
            self._model = TextEmbedding(model_name=self.model_name)
        except Exception as e:
            logger.warning(
                f"FastEmbed model '{self.model_name}' could not be loaded locally ({e}). "
                "Falling back to deterministic feature-hash embedding."
            )

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_documents(self, texts: List[str], batch_size: int = 8) -> List[List[float]]:
        if not texts:
            return []
        if self._model is not None:
            try:
                all_vectors: List[List[float]] = []
                step = max(1, batch_size)
                for i in range(0, len(texts), step):
                    batch = texts[i : i + step]
                    embeddings_gen = self._model.embed(batch, batch_size=step)
                    all_vectors.extend(embedding.tolist() for embedding in embeddings_gen)
                return all_vectors
            except Exception as e:
                logger.warning(f"FastEmbed inference failed ({e}), using fallback embedder.")
        return self._fallback.embed_documents(texts)

    def embed_query(self, text: str) -> List[float]:
        if self._model is not None:
            try:
                embeddings_gen = self._model.embed([text])
                return next(embeddings_gen).tolist()
            except Exception as e:
                logger.warning(f"FastEmbed query inference failed ({e}), using fallback embedder.")
        return self._fallback.embed_query(text)


class OpenAIEmbeddings(BaseEmbeddings):
    """OpenAI API vector embeddings client."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "text-embedding-3-small",
        dimension: int = 1536,
    ) -> None:
        self.api_key = api_key or get_settings().openai_api_key
        self.model = model
        self._dimension = dimension
        self._fallback = MockEmbeddings(dimension=dimension)

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        if not self.api_key:
            return self._fallback.embed_documents(texts)

        import json
        import urllib.request

        req = urllib.request.Request(
            "https://api.openai.com/v1/embeddings",
            data=json.dumps({"input": texts, "model": self.model}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return [item["embedding"] for item in data["data"]]

    def embed_query(self, text: str) -> List[float]:
        return self.embed_documents([text])[0]


class CachedEmbeddings(BaseEmbeddings):
    """Thread-safe LRU query embedding cache decorator to cut retrieval TTFT."""

    def __init__(self, inner: BaseEmbeddings, max_size: int = 1024) -> None:
        self._inner = inner
        self._max_size = max(1, max_size)
        self._cache: OrderedDict[str, List[float]] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    @property
    def dimension(self) -> int:
        return self._inner.dimension

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._inner.embed_documents(texts)

    def embed_query(self, text: str) -> List[float]:
        normalized = " ".join(text.strip().split())
        key = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
                self.hits += 1
                return list(cached)
            self.misses += 1

        vector = self._inner.embed_query(text)
        with self._lock:
            self._cache[key] = list(vector)
            self._cache.move_to_end(key)
            if len(self._cache) > self._max_size:
                self._cache.popitem(last=False)
        return vector


def get_embedding_provider(provider: Optional[str] = None, enable_cache: bool = True) -> BaseEmbeddings:
    """Factory creating the configured embedding model provider."""
    settings = get_settings()
    selected = (provider or settings.embedding_provider).lower()

    if selected == "mock":
        return MockEmbeddings(dimension=settings.embedding_dimension)

    if selected == "openai":
        base: BaseEmbeddings = OpenAIEmbeddings()
    else:
        base = LocalEmbeddings(
            model_name=settings.local_embedding_model,
            dimension=settings.embedding_dimension,
        )
    return CachedEmbeddings(base) if enable_cache else base
