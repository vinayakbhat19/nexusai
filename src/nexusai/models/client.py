"""LLM clients and mock providers."""

from __future__ import annotations

import json
from typing import Any, Callable, List, Optional

from nexusai.models.base import BaseLLM, ChatMessage, LLMResponse, MessageRole


class MockLLM(BaseLLM):
    """Mock LLM implementation for automated tests, demonstrations, and offline usage."""

    def __init__(
        self,
        default_response: str = "Mock response from NexusAI LLM.",
        custom_responder: Optional[Callable[[List[ChatMessage]], LLMResponse]] = None,
    ):
        self.default_response = default_response
        self.custom_responder = custom_responder
        self.history: List[List[ChatMessage]] = []

    def generate(self, prompt: str, **kwargs: Any) -> str:
        msg = ChatMessage.user(prompt)
        res = self.chat([msg], **kwargs)
        return res.content

    def chat(self, messages: List[ChatMessage], **kwargs: Any) -> LLMResponse:
        self.history.append(messages)

        if self.custom_responder:
            return self.custom_responder(messages)

        # Basic default behavior
        last_message = messages[-1].content if messages else ""
        return LLMResponse(
            content=f"{self.default_response} (Echo: {last_message[:30]}...)"
            if last_message
            else self.default_response,
            role=MessageRole.ASSISTANT,
            usage={
                "prompt_tokens": sum(len(m.content) for m in messages),
                "completion_tokens": len(self.default_response),
            },
        )


class OpenAILLM(BaseLLM):
    """Direct OpenAI API integration wrapper."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o-mini",
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ):
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate(self, prompt: str, **kwargs: Any) -> str:
        res = self.chat([ChatMessage.user(prompt)], **kwargs)
        return res.content

    def chat(self, messages: List[ChatMessage], **kwargs: Any) -> LLMResponse:
        if not self.api_key:
            return MockLLM().chat(messages, **kwargs)

        import urllib.request

        payload = {
            "model": kwargs.get("model", self.model),
            "messages": [m.to_dict() for m in messages],
            "temperature": kwargs.get("temperature", self.temperature),
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
        }

        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            choice = data["choices"][0]
            content = choice["message"].get("content", "")
            return LLMResponse(
                content=content or "",
                role=MessageRole.ASSISTANT,
                raw=data,
            )
