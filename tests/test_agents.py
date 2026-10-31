"""Unit tests for the LangGraph agent workflow."""

from typing import List

from nexusai.agents.workflow import AgentWorkflow
from nexusai.models.providers import MockLLM
from nexusai.schemas import ChatMessage, ModelProvider, ModelResponse
from nexusai.tools.calculator import CalculatorTool
from nexusai.tools.registry import ToolRegistry


def test_agent_direct_final_answer():
    def direct_responder(messages: List[ChatMessage]) -> ModelResponse:
        return ModelResponse(
            content="Final Answer: Paris is the capital of France.",
            model="mock",
            provider=ModelProvider.MOCK,
        )

    llm = MockLLM(custom_responder=direct_responder)
    agent = AgentWorkflow(llm=llm)

    response = agent.run("What is the capital of France?")
    assert response.output == "Paris is the capital of France."
    assert len(response.steps) >= 1
    assert response.metadata["iterations"] == 0


def test_agent_tool_calling_loop():
    calc = CalculatorTool()
    registry = ToolRegistry()
    registry.register(calc)

    call_count = 0

    def react_responder(messages: List[ChatMessage]) -> ModelResponse:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return ModelResponse(
                content='Thought: I need to calculate 25 * 4.\nAction: calculator\nAction Input: {"expression": "25 * 4"}',
                model="mock",
                provider=ModelProvider.MOCK,
            )
        return ModelResponse(
            content="Thought: The calculation output is 100.\nFinal Answer: The result is 100.",
            model="mock",
            provider=ModelProvider.MOCK,
        )

    llm = MockLLM(custom_responder=react_responder)
    agent = AgentWorkflow(llm=llm, registry=registry)

    response = agent.run("Calculate 25 * 4")
    assert response.output == "The result is 100."
    assert len(response.steps) >= 2
    assert response.steps[0].action == "calculator"
    assert response.steps[0].observation == "100"
    assert response.metadata["tool_results_count"] == 1


def test_agent_max_step_termination():
    # Model loops on tool calls without reaching final answer
    def infinite_responder(messages: List[ChatMessage]) -> ModelResponse:
        return ModelResponse(
            content='Thought: Loop step\nAction: calculator\nAction Input: {"expression": "1 + 1"}',
            model="mock",
            provider=ModelProvider.MOCK,
        )

    llm = MockLLM(custom_responder=infinite_responder)
    calc = CalculatorTool()
    registry = ToolRegistry()
    registry.register(calc)

    agent = AgentWorkflow(llm=llm, registry=registry, max_iterations=2)
    response = agent.run("Induce loop")

    assert response.metadata["iterations"] <= 3
    assert response.metadata["abstained"] is True or "step limit" in response.output.lower()
