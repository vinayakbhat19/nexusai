"""Unit tests for the explainable model router."""

from nexusai.models.router import ModelRouter
from nexusai.schemas import ModelProvider, TaskType


def test_router_task_classification():
    router = ModelRouter()

    assert router.classify_task("Summarize the Q3 financial report.") == TaskType.SUMMARIZATION
    assert router.classify_task("Calculate the average salary from the CSV data.") == TaskType.TOOL_CALL
    assert router.classify_task("Refactor the auth function to fix a bug in codebase.") == TaskType.CODE_ANALYSIS
    assert router.classify_task("Compare and contrast the findings across both research papers.") == TaskType.RESEARCH
    assert router.classify_task("What is the primary objective of NexusAI?") == TaskType.DOCUMENT_QA


def test_router_explains_decision():
    router = ModelRouter()
    decision = router.route("What are the key features of the platform?")

    assert decision.task_type == TaskType.DOCUMENT_QA
    assert decision.selected_provider in (ModelProvider.OLLAMA, ModelProvider.GEMINI, ModelProvider.MOCK)
    assert len(decision.reason) > 10
    assert decision.confidence > 0.0


def test_router_user_preference():
    router = ModelRouter()
    decision = router.route("Summarize doc", preferred_provider=ModelProvider.MOCK)

    assert decision.selected_provider == ModelProvider.MOCK
    assert "Explicit user preference" in decision.reason


def test_router_search_the_web_classification():
    router = ModelRouter()

    assert router.classify_task("search the web for: what is rag") == TaskType.TOOL_CALL
    assert router.classify_task("search the web for: rag in ai") == TaskType.TOOL_CALL
    assert router.classify_task("search the web for: python function syntax") == TaskType.TOOL_CALL
    assert router.classify_task("look up retrieval augmented generation") == TaskType.TOOL_CALL
