"""Unit tests for token-budget conversational memory."""

import pytest
from nexusai.chat.memory import TokenBudgetMemory
from nexusai.schemas import ChatMessage, MessageRole


def test_system_prompt_survives_long_conversation():
    """Verify that under massive conversational history, the system prompt and instructions

    remain preserved, and total assembled prompt strictly respects the token budget.
    """
    memory = TokenBudgetMemory(total_budget=4096, system_reserve_ratio=0.3)
    system_instruction = "You are Foxy 3.8B. Always cite document sources with [Source X: filename]."

    # 5 older massive messages (~6,000 tokens each) that overflow
    huge_text = "Data science placement preparation algorithmic study " * 1000
    older_messages = [
        ChatMessage(
            role=MessageRole.USER if i % 2 == 0 else MessageRole.ASSISTANT,
            content=f"Old Message {i}: {huge_text}",
        )
        for i in range(5)
    ]
    # 5 recent conversational messages (~100 tokens each)
    recent_messages = [
        ChatMessage(
            role=MessageRole.USER if i % 2 == 0 else MessageRole.ASSISTANT,
            content=f"Recent Message {i}: We discussed dynamic programming, recursion, memoization, and graph algorithms in detail.",
        )
        for i in range(5)
    ]
    messages = older_messages + recent_messages

    assembled = memory.assemble_prompt(
        system_prompt=system_instruction,
        history=messages,
        current_query="How do I prepare for dynamic programming interviews?",
    )

    # 1. System instruction must be preserved completely
    assert assembled[0].role == MessageRole.SYSTEM
    assert system_instruction in assembled[0].content
    assert "[Source X: filename]" in assembled[0].content

    # 2. Total token count of assembled prompt must fit inside budget (4096 tokens)
    total_tokens = sum(memory.count_tokens(m.content) for m in assembled)
    assert total_tokens <= 4096, f"Assembled prompt exceeded budget: {total_tokens} > 4096"
    assert total_tokens > 200, "Assembled prompt was unexpectedly empty"
