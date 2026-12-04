"""Intelligent, explainable model router based on task analysis and provider availability."""

from __future__ import annotations

import logging
import time
from typing import ClassVar, Optional, Tuple

import httpx

from nexusai.config import get_settings
from nexusai.schemas import ModelProvider, RoutingDecision, TaskType

logger = logging.getLogger(__name__)


class ModelRouter:
    """Classifies incoming tasks and routes requests to the optimal model provider."""

    _ollama_cache: ClassVar[Optional[Tuple[float, bool]]] = None

    def __init__(
        self,
        default_provider: Optional[ModelProvider] = None,
        default_model: Optional[str] = None,
    ) -> None:
        self.settings = get_settings()
        self.default_provider = default_provider or ModelProvider(self.settings.default_provider)
        self.default_model = default_model or self.settings.default_ollama_model

    def classify_task(self, text: str) -> TaskType:
        """Heuristically identify the task category from query patterns and keywords."""
        lower = text.lower()

        # Explicit web search or URL fetch requests take precedence over topic keywords
        if any(
            w in lower
            for w in (
                "search the web",
                "search web",
                "web search",
                "look up",
                "http://",
                "https://",
            )
        ):
            return TaskType.TOOL_CALL

        # Code analysis indicators
        if any(w in lower for w in ("def ", "class ", "function", "refactor", "bug", "syntax", "codebase", "git ")):
            return TaskType.CODE_ANALYSIS

        # Tool execution indicators
        if any(
            w in lower
            for w in (
                "calculate",
                "math",
                "sum of",
                "csv",
                "average of",
                "plot",
                "filter rows",
            )
        ):
            return TaskType.TOOL_CALL

        # Summarization indicators
        if any(w in lower for w in ("summarize", "summary", "tldr", "briefly explain", "overview of")):
            return TaskType.SUMMARIZATION

        # Multi-document / research synthesis
        if any(
            w in lower
            for w in ("compare", "contrast", "synthesize", "deep dive", "research report", "thorough analysis")
        ):
            return TaskType.RESEARCH

        # Document Q&A default for typical questions
        if any(w in lower for w in ("what", "where", "when", "why", "how", "who", "which", "?", "according to")):
            return TaskType.DOCUMENT_QA

        return TaskType.GENERAL

    def _is_ollama_alive(self) -> bool:
        """Check if local Ollama daemon is reachable with 10-second TTL cache."""
        if not self.settings.ollama_base_url:
            return False
        now = time.time()
        if ModelRouter._ollama_cache is not None:
            ts, alive = ModelRouter._ollama_cache
            if now - ts < 10.0:
                return alive

        try:
            with httpx.Client(timeout=0.5) as client:
                resp = client.get(
                    f"{self.settings.ollama_base_url.rstrip('/')}/api/tags",
                    headers={"User-Agent": "NexusAI-HealthCheck"},
                )
                alive = resp.status_code == 200
        except Exception:
            alive = False

        ModelRouter._ollama_cache = (now, alive)
        return alive

    def is_provider_available(self, provider: ModelProvider) -> bool:
        """Check if provider credentials or endpoints are available."""
        if provider == ModelProvider.MOCK:
            return True
        elif provider == ModelProvider.GEMINI:
            return bool(self.settings.gemini_api_key)
        elif provider == ModelProvider.OPENAI:
            return bool(self.settings.openai_api_key)
        elif provider == ModelProvider.OPENROUTER:
            return bool(self.settings.openrouter_api_key)
        elif provider == ModelProvider.OLLAMA:
            return self._is_ollama_alive()
        return False

    def route(self, task_or_query: str, preferred_provider: Optional[ModelProvider] = None) -> RoutingDecision:
        """Evaluate task attributes and return an explainable routing decision."""
        task_type = self.classify_task(task_or_query)

        # 1. Honor explicit user preference if available
        if preferred_provider and self.is_provider_available(preferred_provider):
            return RoutingDecision(
                task_type=task_type,
                selected_provider=preferred_provider,
                selected_model=self._model_for(preferred_provider),
                reason=f"Explicit user preference selected: {preferred_provider.value}",
                confidence=1.0,
            )

        # 2. Complex research synthesis -> Stronger cloud model if available, else local
        if task_type == TaskType.RESEARCH:
            if self.is_provider_available(ModelProvider.GEMINI):
                return RoutingDecision(
                    task_type=task_type,
                    selected_provider=ModelProvider.GEMINI,
                    selected_model=self.settings.default_gemini_model,
                    reason="Complex research synthesis routed to Gemini for high context window and reasoning.",
                    confidence=0.92,
                )
            elif self.is_provider_available(ModelProvider.OPENAI):
                return RoutingDecision(
                    task_type=task_type,
                    selected_provider=ModelProvider.OPENAI,
                    selected_model=self.settings.default_openai_model,
                    reason="Complex research synthesis routed to OpenAI for strong reasoning.",
                    confidence=0.90,
                )

        # 3. Tool execution -> Provider with robust tool-calling support
        if task_type == TaskType.TOOL_CALL:
            if self.is_provider_available(ModelProvider.GEMINI):
                return RoutingDecision(
                    task_type=task_type,
                    selected_provider=ModelProvider.GEMINI,
                    selected_model=self.settings.default_gemini_model,
                    reason="Tool-dependent task routed to Gemini for native function calling.",
                    confidence=0.95,
                )

        # 4. Summarization / Document QA / General -> Fast local model (Ollama) or configured default
        if self.is_provider_available(self.default_provider):
            return RoutingDecision(
                task_type=task_type,
                selected_provider=self.default_provider,
                selected_model=self._model_for(self.default_provider),
                reason=f"Task '{task_type.value}' routed to default provider ({self.default_provider.value}).",
                confidence=0.88,
            )

        # Fallback to alternative active cloud providers if default is unavailable
        if self.is_provider_available(ModelProvider.GEMINI):
            return RoutingDecision(
                task_type=task_type,
                selected_provider=ModelProvider.GEMINI,
                selected_model=self.settings.default_gemini_model,
                reason=f"Default provider '{self.default_provider.value}' is offline; routed to active Gemini cloud provider.",
                confidence=0.85,
            )
        elif self.is_provider_available(ModelProvider.OPENAI):
            return RoutingDecision(
                task_type=task_type,
                selected_provider=ModelProvider.OPENAI,
                selected_model=self.settings.default_openai_model,
                reason=f"Default provider '{self.default_provider.value}' is offline; routed to active OpenAI cloud provider.",
                confidence=0.85,
            )

        # 5. Fallback to mock provider in isolated dev/test environments
        return RoutingDecision(
            task_type=task_type,
            selected_provider=ModelProvider.MOCK,
            selected_model="mock-model-v1",
            reason=f"Target provider '{self.default_provider.value}' is offline and cloud API keys unconfigured; routed to local mock engine.",
            confidence=0.75,
        )

    def _model_for(self, provider: ModelProvider) -> str:
        if provider == ModelProvider.OLLAMA:
            from nexusai.models.providers import OllamaProvider

            try:
                op = OllamaProvider()
                return op.default_model
            except Exception:
                return self.settings.default_ollama_model
        elif provider == ModelProvider.GEMINI:
            return self.settings.default_gemini_model
        elif provider == ModelProvider.OPENAI:
            return self.settings.default_openai_model
        elif provider == ModelProvider.OPENROUTER:
            return self.settings.default_openrouter_model
        return "mock-model-v1"
