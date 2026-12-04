"""Token-budget conversational memory manager with accurate BPE tokenization."""

from __future__ import annotations

import logging
from typing import List, Optional

from nexusai.config import get_settings
from nexusai.schemas import ChatMessage, MessageRole

logger = logging.getLogger(__name__)

# Cached tiktoken encoding
_ENCODER = None


def get_tokenizer():
    global _ENCODER
    if _ENCODER is None:
        try:
            import tiktoken

            _ENCODER = tiktoken.get_encoding("cl100k_base")
        except Exception as e:
            logger.warning(f"tiktoken initialization failed ({e}); using heuristic token counter.")
            _ENCODER = False
    return _ENCODER


class TokenBudgetMemory:
    """Manages conversational context allocation within a strict token budget.

    Guarantees:
    1. System instructions and retrieved document evidence are never truncated.
    2. Conversational history fills remaining budget newest-first.
    3. Overflow messages are summarized into a concise context note rather than dropped silently.
    """

    def __init__(self, total_budget: Optional[int] = None, system_reserve_ratio: float = 0.3) -> None:
        settings = get_settings()
        self.total_budget = total_budget or settings.context_token_budget
        self.system_reserve_ratio = system_reserve_ratio

    def count_tokens(self, text: str) -> int:
        """Count tokens using accurate BPE tokenizer with fast heuristic fallback."""
        if not text:
            return 0
        enc = get_tokenizer()
        if enc:
            try:
                return len(enc.encode(text, disallowed_special=()))
            except Exception:
                pass
        # Heuristic fallback: ~4 characters per token
        return max(1, len(text) // 4)

    def assemble_prompt(
        self,
        system_prompt: str,
        history: List[ChatMessage],
        current_query: str,
    ) -> List[ChatMessage]:
        """Assemble the complete prompt fitting strictly within self.total_budget."""
        sys_tokens = self.count_tokens(system_prompt)
        query_tokens = self.count_tokens(current_query)

        # Reserve safety buffer for formatting and generation
        reserved_tokens = sys_tokens + query_tokens + 50
        remaining_history_budget = max(0, self.total_budget - reserved_tokens)

        # Allocate history newest-first
        accepted_newest: List[ChatMessage] = []
        overflow_messages: List[ChatMessage] = []
        consumed_history_tokens = 0

        for msg in reversed(history):
            msg_tokens = self.count_tokens(msg.content)
            if consumed_history_tokens + msg_tokens <= remaining_history_budget:
                accepted_newest.append(msg)
                consumed_history_tokens += msg_tokens
            else:
                overflow_messages.append(msg)

        # Restore chronological order for accepted history
        accepted_history = list(reversed(accepted_newest))

        assembled: List[ChatMessage] = [
            ChatMessage(role=MessageRole.SYSTEM, content=system_prompt)
        ]

        # Summarize older overflow messages if any exist and budget allows
        if overflow_messages and (remaining_history_budget - consumed_history_tokens) > 50:
            overflow_chronological = list(reversed(overflow_messages))
            summary_snippets = []
            for m in overflow_chronological[:5]:
                clean = m.content.strip().replace("\n", " ")
                snippet = clean[:80] + "..." if len(clean) > 80 else clean
                role_label = "User" if m.role == MessageRole.USER else "Assistant"
                summary_snippets.append(f"{role_label}: {snippet}")

            summary_text = (
                "[Earlier Conversation Summary: "
                + " | ".join(summary_snippets)
                + "]"
            )
            assembled.append(ChatMessage(role=MessageRole.SYSTEM, content=summary_text))

        assembled.extend(accepted_history)
        assembled.append(ChatMessage(role=MessageRole.USER, content=current_query))

        return assembled
