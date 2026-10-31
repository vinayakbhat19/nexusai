"""Base classes, enums, and data schemas for language models."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class MessageRole(str, Enum):
    """Supported roles in a chat conversation."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass
class ChatMessage:
    """A single message within a chat conversation."""

    role: MessageRole | str
    content: str
    name: Optional[str] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "role": str(self.role.value if isinstance(self.role, MessageRole) else self.role),
            "content": self.content,
        }
        if self.name:
            result["name"] = self.name
        if self.tool_calls:
            result["tool_calls"] = self.tool_calls
        return result

    @classmethod
    def system(cls, content: str) -> ChatMessage:
        return cls(role=MessageRole.SYSTEM, content=content)

    @classmethod
    def user(cls, content: str) -> ChatMessage:
        return cls(role=MessageRole.USER, content=content)

    @classmethod
    def assistant(cls, content: str, tool_calls: Optional[List[Dict[str, Any]]] = None) -> ChatMessage:
        return cls(role=MessageRole.ASSISTANT, content=content, tool_calls=tool_calls)

    @classmethod
    def tool(cls, content: str, name: Optional[str] = None) -> ChatMessage:
        return cls(role=MessageRole.TOOL, content=content, name=name)


@dataclass
class LLMResponse:
    """Structured response from an LLM invocation."""

    content: str
    role: MessageRole = MessageRole.ASSISTANT
    tool_calls: Optional[List[Dict[str, Any]]] = None
    usage: Dict[str, int] = field(default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0})
    raw: Optional[Dict[str, Any]] = None


class BaseLLM(ABC):
    """Abstract interface for large language model providers."""

    @abstractmethod
    def generate(self, prompt: str, **kwargs: Any) -> str:
        """Simple completion for a plain text prompt."""
        pass

    @abstractmethod
    def chat(self, messages: List[ChatMessage], **kwargs: Any) -> LLMResponse:
        """Conversational chat completion accepting a list of ChatMessages."""
        pass
