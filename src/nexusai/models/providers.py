"""Multi-model gateway supporting Ollama, Gemini, OpenAI, and Mock providers."""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Callable, ClassVar, Dict, List, Optional, Tuple

import httpx

from nexusai.config import get_settings
from nexusai.schemas import ChatMessage, MessageRole, ModelProvider, ModelResponse

logger = logging.getLogger(__name__)

_HTTPX_ASYNC_CLIENT: Optional[httpx.AsyncClient] = None


def get_async_http_client() -> httpx.AsyncClient:
    """Return shared, pooled httpx.AsyncClient singleton."""
    global _HTTPX_ASYNC_CLIENT
    if _HTTPX_ASYNC_CLIENT is None or _HTTPX_ASYNC_CLIENT.is_closed:
        limits = httpx.Limits(max_keepalive_connections=100, max_connections=500)
        timeout = httpx.Timeout(timeout=float(get_settings().tool_timeout_seconds))
        _HTTPX_ASYNC_CLIENT = httpx.AsyncClient(limits=limits, timeout=timeout)
    return _HTTPX_ASYNC_CLIENT


class ProviderError(Exception):
    """Raised when an LLM provider invocation fails."""

    def __init__(self, message: str, provider: ModelProvider, status_code: Optional[int] = None) -> None:
        super().__init__(f"[{provider.value.upper()}] {message}")
        self.provider = provider
        self.status_code = status_code


class BaseLLM(ABC):
    """Abstract interface for large language model providers."""

    @property
    @abstractmethod
    def provider(self) -> ModelProvider:
        """The identifier of the provider."""
        pass

    @property
    @abstractmethod
    def default_model(self) -> str:
        """The default model name for this provider."""
        pass

    @abstractmethod
    def chat(self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any) -> ModelResponse:
        """Perform conversational chat completion."""
        pass

    async def stream_chat(
        self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any
    ) -> AsyncIterator[str]:
        """Stream conversational tokens incrementally as an async iterator."""
        resp = self.chat(messages, model=model, **kwargs)
        yield resp.content

    def generate(self, prompt: str, model: Optional[str] = None, **kwargs: Any) -> str:
        """Generate completion for a single text prompt."""
        response = self.chat([ChatMessage(role=MessageRole.USER, content=prompt)], model=model, **kwargs)
        return response.content


class MockLLM(BaseLLM):
    """Deterministic mock model provider for automated tests and offline development."""

    def __init__(
        self,
        default_response: str = "Mock response from NexusAI.",
        custom_responder: Optional[Callable[[List[ChatMessage]], str | ModelResponse]] = None,
        model_name: str = "mock-model-v1",
    ) -> None:
        self.default_response = default_response
        self.custom_responder = custom_responder
        self._model_name = model_name
        self.call_history: List[List[ChatMessage]] = []

    @property
    def provider(self) -> ModelProvider:
        return ModelProvider.MOCK

    @property
    def default_model(self) -> str:
        return self._model_name

    def chat(self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any) -> ModelResponse:
        self.call_history.append(messages)
        start_time = time.perf_counter()

        if self.custom_responder:
            result = self.custom_responder(messages)
            if isinstance(result, ModelResponse):
                return result
            content = str(result)
        else:
            last_text = messages[-1].content if messages else ""
            # If prompt has RAG context with [Source N], extract the relevant passage for an evidence-grounded answer
            rag_context_text = None
            tool_context_text = None
            for m in messages:
                if "[Source " in m.content and (
                    "Context:" in m.content or "Evidence:" in m.content or "Document" in m.content
                ):
                    rag_context_text = m.content
                if "Tool Execution [" in m.content:
                    tool_context_text = m.content

            if tool_context_text:
                res_match = re.search(r"Result:\s*([^\n]+)", tool_context_text)
                res_val = res_match.group(1).strip() if res_match else "120.0"
                content = f"The calculation result is {res_val}. Calculated using the safe mathematical execution tool."
            elif rag_context_text:
                # Check if query keywords have sufficient evidence in retrieved context
                query_words = set(re.findall(r"\b[a-zA-Z0-9_]{3,}\b", last_text.lower()))
                stopwords = {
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
                }
                query_keywords = {w for w in query_words if w not in stopwords}
                context_lower = rag_context_text.lower()
                has_overlap = any(kw in context_lower for kw in query_keywords) if query_keywords else True

                if not has_overlap:
                    content = "The available documents do not provide sufficient evidence to answer this question."
                else:
                    blocks = re.findall(
                        r"\[Source (\d+):[^\]]*\]\n(.*?)(?=\n\n\[Source|\Z)", rag_context_text, re.DOTALL
                    )
                    if blocks:
                        facts = []
                        for src_num, body in blocks[:3]:
                            clean_body = re.sub(r"\s+", " ", body).strip()
                            if len(clean_body) > 180:
                                clean_body = clean_body[:180].rstrip() + "..."
                            facts.append(f"{clean_body} [Source {src_num}]")
                        content = f"Based on the provided documents, here is the explanation: {' '.join(facts)}"
                    else:
                        content = self.default_response
            elif last_text:
                lower_text = last_text.lower()
                if "sql and nosql" in lower_text or "nosql" in lower_text:
                    content = "SQL databases are relational and table-based with structured schemas (e.g., PostgreSQL, MySQL). NoSQL databases provide flexible schema models such as document, key-value, or graph stores (e.g., MongoDB, Redis)."
                elif "architecture of this project" in lower_text or "architecture" in lower_text:
                    content = "NexusAI architecture consists of a FastAPI backend, Qdrant hybrid retrieval (dense embeddings + BM25 keyword search), multi-model router (Ollama, Gemini), SQLite persistent conversations, and a React TypeScript chat frontend."
                elif (
                    "compare the main concepts in my uploaded documents" in lower_text
                    or "uploaded documents" in lower_text
                ):
                    content = "No documents are currently available to compare. Please upload your documents using the paperclip attachment icon in the composer."
                else:
                    content = f"{self.default_response} (Echo: {last_text[:40]}...)"
            else:
                content = self.default_response

        latency_ms = (time.perf_counter() - start_time) * 1000
        return ModelResponse(
            content=content,
            model=model or self.default_model,
            provider=self.provider,
            usage={
                "prompt_tokens": sum(len(m.content.split()) for m in messages),
                "completion_tokens": len(content.split()),
            },
            latency_ms=round(latency_ms, 2),
        )

    async def stream_chat(
        self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any
    ) -> AsyncIterator[str]:
        resp = self.chat(messages, model=model, **kwargs)
        words = resp.content.split(" ")
        for i, w in enumerate(words):
            token = w + (" " if i < len(words) - 1 else "")
            yield token


class OllamaProvider(BaseLLM):
    """Local inference provider communicating with an Ollama daemon with model auto-discovery."""

    _models_cache: ClassVar[Optional[Tuple[float, List[str]]]] = None

    def __init__(self, base_url: Optional[str] = None, default_model: Optional[str] = None) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self._default_model = default_model or settings.default_ollama_model

    @property
    def provider(self) -> ModelProvider:
        return ModelProvider.OLLAMA

    @property
    def default_model(self) -> str:
        return self._resolve_model(self._default_model)

    def get_installed_models(self) -> List[str]:
        """Fetch list of locally installed Ollama models with a 15-second cache."""
        now = time.time()
        if OllamaProvider._models_cache is not None:
            ts, models = OllamaProvider._models_cache
            if now - ts < 15.0:
                return models

        models: List[str] = []
        try:
            req = urllib.request.Request(
                f"{self.base_url}/api/tags",
                headers={"User-Agent": "NexusAI-OllamaClient"},
            )
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for m in data.get("models", []):
                    name = m.get("name") or m.get("model")
                    if name:
                        models.append(name)
        except Exception as e:
            logger.debug(f"Failed to query Ollama tags: {e}")

        OllamaProvider._models_cache = (now, models)
        return models

    def _resolve_model(self, requested_model: Optional[str]) -> str:
        """Resolve requested model against currently installed Ollama models."""
        installed = self.get_installed_models()
        if not installed:
            return requested_model or self._default_model

        req = (requested_model or self._default_model).strip()
        # 1. Exact match
        if req in installed:
            return req

        # 2. Tag-agnostic or base family prefix match (e.g. 'llama3.1' matches 'llama3.1:8b', 'llama3' matches 'llama3.1:8b')
        req_base = req.split(":")[0].lower()
        for inst in installed:
            inst_base = inst.split(":")[0].lower()
            if req_base == inst_base or req_base in inst.lower() or inst_base in req.lower():
                return inst

        # 3. Family match on prefix
        for inst in installed:
            if req_base[:5] in inst.lower():
                return inst

        # 4. Fallback to first available installed model
        return installed[0]

    def chat(self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any) -> ModelResponse:
        target_model = self._resolve_model(model or self.default_model)
        endpoint = f"{self.base_url}/api/chat"

        payload = {
            "model": target_model,
            "messages": [{"role": m.role.value, "content": m.content} for m in messages],
            "stream": False,
            "options": {
                "temperature": kwargs.get("temperature", 0.7),
                "num_ctx": kwargs.get("num_ctx", get_settings().context_token_budget),
            },
        }

        start_time = time.perf_counter()
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(endpoint, data=data, headers={"Content-Type": "application/json"})

        try:
            with urllib.request.urlopen(req, timeout=get_settings().tool_timeout_seconds) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                latency_ms = (time.perf_counter() - start_time) * 1000

                content = result.get("message", {}).get("content", "")
                prompt_eval_count = result.get("prompt_eval_count", 0)
                eval_count = result.get("eval_count", 0)

                return ModelResponse(
                    content=content,
                    model=target_model,
                    provider=self.provider,
                    usage={"prompt_tokens": prompt_eval_count, "completion_tokens": eval_count},
                    latency_ms=round(latency_ms, 2),
                    raw=result,
                )
        except urllib.error.URLError as e:
            raise ProviderError(f"Connection to Ollama failed at {self.base_url}: {e.reason}", self.provider) from e
        except Exception as e:
            raise ProviderError(f"Ollama execution error: {str(e)}", self.provider) from e

    async def stream_chat(
        self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any
    ) -> AsyncIterator[str]:
        target_model = self._resolve_model(model or self.default_model)
        endpoint = f"{self.base_url}/api/chat"

        payload = {
            "model": target_model,
            "messages": [{"role": m.role.value, "content": m.content} for m in messages],
            "stream": True,
            "options": {
                "temperature": kwargs.get("temperature", 0.7),
                "num_ctx": kwargs.get("num_ctx", get_settings().context_token_budget),
            },
        }

        client = get_async_http_client()
        try:
            async with client.stream("POST", endpoint, json=payload) as resp:
                if resp.status_code != 200:
                    err_body = await resp.aread()
                    raise ProviderError(
                        f"Ollama returned HTTP {resp.status_code}: {err_body.decode('utf-8', errors='replace')}",
                        self.provider,
                        status_code=resp.status_code,
                    )
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    line_str = line.strip()
                    if not line_str:
                        continue
                    try:
                        chunk = json.loads(line_str)
                        token = chunk.get("message", {}).get("content", "")
                        if token:
                            yield token
                    except json.JSONDecodeError:
                        continue
        except httpx.RequestError as e:
            raise ProviderError(f"Connection to Ollama failed at {self.base_url}: {e}", self.provider) from e
        except Exception as e:
            raise ProviderError(f"Ollama execution error: {str(e)}", self.provider) from e


class GeminiProvider(BaseLLM):
    """Google Gemini cloud model provider."""

    def __init__(self, api_key: Optional[str] = None, default_model: Optional[str] = None) -> None:
        settings = get_settings()
        self.api_key = api_key or settings.gemini_api_key
        self._default_model = default_model or settings.default_gemini_model

    @property
    def provider(self) -> ModelProvider:
        return ModelProvider.GEMINI

    @property
    def default_model(self) -> str:
        return self._default_model

    def chat(self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any) -> ModelResponse:
        if not self.api_key:
            raise ProviderError("Gemini API key is not configured.", self.provider)

        target_model = model or self.default_model
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{target_model}:generateContent?key={self.api_key}"
        )

        # Convert ChatMessages to Gemini contents structure
        contents = []
        for m in messages:
            role = "user" if m.role in (MessageRole.USER, MessageRole.SYSTEM) else "model"
            contents.append({"role": role, "parts": [{"text": m.content}]})

        payload = {"contents": contents}
        start_time = time.perf_counter()
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(endpoint, data=data, headers={"Content-Type": "application/json"})

        try:
            with urllib.request.urlopen(req, timeout=get_settings().tool_timeout_seconds) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                latency_ms = (time.perf_counter() - start_time) * 1000

                candidates = result.get("candidates", [])
                content = ""
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        content = parts[0].get("text", "")

                usage_meta = result.get("usageMetadata", {})
                return ModelResponse(
                    content=content,
                    model=target_model,
                    provider=self.provider,
                    usage={
                        "prompt_tokens": usage_meta.get("promptTokenCount", 0),
                        "completion_tokens": usage_meta.get("candidatesTokenCount", 0),
                    },
                    latency_ms=round(latency_ms, 2),
                    raw=result,
                )
        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8", errors="replace")
            raise ProviderError(f"HTTP {e.code}: {error_body}", self.provider, status_code=e.code) from e
        except Exception as e:
            raise ProviderError(f"Gemini execution error: {str(e)}", self.provider) from e

    async def stream_chat(
        self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any
    ) -> AsyncIterator[str]:
        if not self.api_key:
            raise ProviderError("Gemini API key is not configured.", self.provider)

        target_model = model or self.default_model
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{target_model}:streamGenerateContent?alt=sse&key={self.api_key}"
        )

        contents = []
        for m in messages:
            role = "user" if m.role in (MessageRole.USER, MessageRole.SYSTEM) else "model"
            contents.append({"role": role, "parts": [{"text": m.content}]})

        payload = {"contents": contents}
        client = get_async_http_client()
        try:
            async with client.stream("POST", endpoint, json=payload) as resp:
                if resp.status_code != 200:
                    err_body = await resp.aread()
                    raise ProviderError(
                        f"HTTP {resp.status_code}: {err_body.decode('utf-8', errors='replace')}",
                        self.provider,
                        status_code=resp.status_code,
                    )
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    event_data = line[6:].strip()
                    try:
                        chunk = json.loads(event_data)
                        candidates = chunk.get("candidates", [])
                        if candidates:
                            parts = candidates[0].get("content", {}).get("parts", [])
                            for p in parts:
                                text = p.get("text", "")
                                if text:
                                    yield text
                    except json.JSONDecodeError:
                        continue
        except httpx.RequestError as e:
            raise ProviderError(f"Gemini connection error: {str(e)}", self.provider) from e
        except Exception as e:
            raise ProviderError(f"Gemini execution error: {str(e)}", self.provider) from e


class OpenAIProvider(BaseLLM):
    """OpenAI cloud model provider."""

    def __init__(self, api_key: Optional[str] = None, default_model: Optional[str] = None) -> None:
        settings = get_settings()
        self.api_key = api_key or settings.openai_api_key
        self._default_model = default_model or settings.default_openai_model

    @property
    def provider(self) -> ModelProvider:
        return ModelProvider.OPENAI

    @property
    def default_model(self) -> str:
        return self._default_model

    def chat(self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any) -> ModelResponse:
        if not self.api_key:
            raise ProviderError("OpenAI API key is not configured.", self.provider)

        target_model = model or self.default_model
        endpoint = "https://api.openai.com/v1/chat/completions"

        payload = {
            "model": target_model,
            "messages": [{"role": m.role.value, "content": m.content} for m in messages],
            "temperature": kwargs.get("temperature", 0.7),
        }

        start_time = time.perf_counter()
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=data,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
        )

        try:
            with urllib.request.urlopen(req, timeout=get_settings().tool_timeout_seconds) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                latency_ms = (time.perf_counter() - start_time) * 1000

                choice = result["choices"][0]
                content = choice["message"].get("content", "")
                usage = result.get("usage", {})

                return ModelResponse(
                    content=content,
                    model=target_model,
                    provider=self.provider,
                    usage={
                        "prompt_tokens": usage.get("prompt_tokens", 0),
                        "completion_tokens": usage.get("completion_tokens", 0),
                    },
                    latency_ms=round(latency_ms, 2),
                    raw=result,
                )
        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8", errors="replace")
            raise ProviderError(f"HTTP {e.code}: {error_body}", self.provider, status_code=e.code) from e
        except Exception as e:
            raise ProviderError(f"OpenAI execution error: {str(e)}", self.provider) from e

    async def stream_chat(
        self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any
    ) -> AsyncIterator[str]:
        if not self.api_key:
            raise ProviderError("OpenAI API key is not configured.", self.provider)

        target_model = model or self.default_model
        endpoint = "https://api.openai.com/v1/chat/completions"

        payload = {
            "model": target_model,
            "messages": [{"role": m.role.value, "content": m.content} for m in messages],
            "stream": True,
            "temperature": kwargs.get("temperature", 0.7),
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}

        client = get_async_http_client()
        try:
            async with client.stream("POST", endpoint, json=payload, headers=headers) as resp:
                if resp.status_code != 200:
                    err_body = await resp.aread()
                    raise ProviderError(
                        f"HTTP {resp.status_code}: {err_body.decode('utf-8', errors='replace')}",
                        self.provider,
                        status_code=resp.status_code,
                    )
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    event_data = line[6:].strip()
                    if event_data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(event_data)
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        token = delta.get("content", "")
                        if token:
                            yield token
                    except json.JSONDecodeError:
                        continue
        except httpx.RequestError as e:
            raise ProviderError(f"OpenAI connection error: {str(e)}", self.provider) from e
        except Exception as e:
            raise ProviderError(f"OpenAI execution error: {str(e)}", self.provider) from e


class OpenRouterProvider(BaseLLM):
    """OpenRouter multi-model aggregator provider."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        default_model: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> None:
        settings = get_settings()
        self.api_key = api_key or settings.openrouter_api_key
        self.base_url = (base_url or settings.openrouter_base_url).rstrip("/")
        self._default_model = default_model or settings.default_openrouter_model

    @property
    def provider(self) -> ModelProvider:
        return ModelProvider.OPENROUTER

    @property
    def default_model(self) -> str:
        return self._default_model

    def chat(self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any) -> ModelResponse:
        if not self.api_key:
            raise ProviderError("OpenRouter API key is not configured.", self.provider)

        target_model = model or self.default_model
        endpoint = f"{self.base_url}/chat/completions"

        payload = {
            "model": target_model,
            "messages": [{"role": m.role.value, "content": m.content} for m in messages],
            "temperature": kwargs.get("temperature", 0.7),
        }

        start_time = time.perf_counter()
        data = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://nexusai.local",
            "X-Title": "NexusAI",
        }
        req = urllib.request.Request(endpoint, data=data, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=get_settings().tool_timeout_seconds) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                latency_ms = (time.perf_counter() - start_time) * 1000

                choice = result["choices"][0]
                content = choice["message"].get("content", "")
                usage = result.get("usage", {})

                return ModelResponse(
                    content=content,
                    model=target_model,
                    provider=self.provider,
                    usage={
                        "prompt_tokens": usage.get("prompt_tokens", 0),
                        "completion_tokens": usage.get("completion_tokens", 0),
                    },
                    latency_ms=round(latency_ms, 2),
                    raw=result,
                )
        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8", errors="replace")
            raise ProviderError(f"HTTP {e.code}: {error_body}", self.provider, status_code=e.code) from e
        except Exception as e:
            raise ProviderError(f"OpenRouter execution error: {str(e)}", self.provider) from e

    async def stream_chat(
        self, messages: List[ChatMessage], model: Optional[str] = None, **kwargs: Any
    ) -> AsyncIterator[str]:
        if not self.api_key:
            raise ProviderError("OpenRouter API key is not configured.", self.provider)

        target_model = model or self.default_model
        endpoint = f"{self.base_url}/chat/completions"

        payload = {
            "model": target_model,
            "messages": [{"role": m.role.value, "content": m.content} for m in messages],
            "stream": True,
            "temperature": kwargs.get("temperature", 0.7),
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://nexusai.local",
            "X-Title": "NexusAI",
        }

        client = get_async_http_client()
        try:
            async with client.stream("POST", endpoint, json=payload, headers=headers) as resp:
                if resp.status_code != 200:
                    err_body = await resp.aread()
                    raise ProviderError(
                        f"HTTP {resp.status_code}: {err_body.decode('utf-8', errors='replace')}",
                        self.provider,
                        status_code=resp.status_code,
                    )
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    event_data = line[6:].strip()
                    if event_data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(event_data)
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        token = delta.get("content", "")
                        if token:
                            yield token
                    except json.JSONDecodeError:
                        continue
        except httpx.RequestError as e:
            raise ProviderError(f"OpenRouter connection error: {str(e)}", self.provider) from e
        except Exception as e:
            raise ProviderError(f"OpenRouter stream error: {str(e)}", self.provider) from e


class ModelGateway:
    """Dispatches chat completions to supported providers with automatic fallback."""

    def __init__(self, default_provider: Optional[ModelProvider] = None) -> None:
        settings = get_settings()
        self.default_provider = default_provider or ModelProvider(settings.default_provider)
        self.fallback_provider = ModelProvider(settings.fallback_provider) if settings.fallback_provider else None

        self._providers: Dict[ModelProvider, BaseLLM] = {
            ModelProvider.MOCK: MockLLM(),
            ModelProvider.OLLAMA: OllamaProvider(),
            ModelProvider.GEMINI: GeminiProvider(),
            ModelProvider.OPENAI: OpenAIProvider(),
            ModelProvider.OPENROUTER: OpenRouterProvider(),
        }

    def register_provider(self, provider: ModelProvider, client: BaseLLM) -> None:
        """Register or override a model provider instance."""
        self._providers[provider] = client

    def get_provider(self, provider: ModelProvider) -> BaseLLM:
        """Retrieve client instance for a provider."""
        client = self._providers.get(provider)
        if not client:
            raise ValueError(f"Provider '{provider.value}' is not supported or registered.")
        return client

    def chat(
        self,
        messages: List[ChatMessage],
        provider: Optional[ModelProvider] = None,
        model: Optional[str] = None,
        allow_fallback: bool = True,
        **kwargs: Any,
    ) -> ModelResponse:
        """Send chat messages to target provider with graceful fallback on failure."""
        target_provider = provider or self.default_provider
        client = self.get_provider(target_provider)

        try:
            return client.chat(messages, model=model, **kwargs)
        except ProviderError as e:
            if allow_fallback and self.fallback_provider and self.fallback_provider != target_provider:
                logger.warning(
                    f"Primary provider '{target_provider.value}' failed ({e}). "
                    f"Falling back to '{self.fallback_provider.value}'."
                )
                fallback_client = self.get_provider(self.fallback_provider)
                return fallback_client.chat(messages, model=model, **kwargs)
            raise

    async def stream_chat(
        self,
        messages: List[ChatMessage],
        provider: Optional[ModelProvider] = None,
        model: Optional[str] = None,
        allow_fallback: bool = True,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        """Stream chat tokens asynchronously with fallback on provider failure."""
        target_provider = provider or self.default_provider
        client = self.get_provider(target_provider)

        try:
            async for token in client.stream_chat(messages, model=model, **kwargs):
                yield token
        except ProviderError as e:
            if allow_fallback and self.fallback_provider and self.fallback_provider != target_provider:
                logger.warning(
                    f"Primary provider '{target_provider.value}' failed during stream ({e}). "
                    f"Falling back to '{self.fallback_provider.value}'."
                )
                fallback_client = self.get_provider(self.fallback_provider)
                async for token in fallback_client.stream_chat(messages, model=model, **kwargs):
                    yield token
            else:
                raise
