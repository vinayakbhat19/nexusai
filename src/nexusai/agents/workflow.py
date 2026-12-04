"""Bounded multi-step agent workflow implemented with LangGraph."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import END, StateGraph

from nexusai.config import get_settings
from nexusai.models.providers import BaseLLM, ModelGateway
from nexusai.schemas import AgentResponse, AgentStep, ChatMessage, MessageRole, ToolCall, ToolResult
from nexusai.tools.calculator import CalculatorTool
from nexusai.tools.codebase_search import CodebaseSearchTool
from nexusai.tools.csv_analysis import CSVAnalysisTool
from nexusai.tools.document_search import DocumentSearchTool
from nexusai.tools.registry import ToolBudget, ToolRegistry

logger = logging.getLogger(__name__)

SYSTEM_PROMPT_TEMPLATE = """You are Foxy AI, an autonomous agent capable of reasoning and using tools.
Solve the user's task using the following reasoning format:

Thought: reason about what to do next
Action: the tool name to invoke (must be one of: {tool_names})
Action Input: valid JSON dictionary of tool arguments
Observation: result will be provided by the system

When you have sufficient information to answer the task:
Thought: I have the final answer.
Final Answer: your comprehensive, evidence-grounded final answer.

Available Tools:
{tool_descriptions}
"""


class AgentState(TypedDict):
    """Explicit state schema for the LangGraph workflow."""

    task: str
    messages: List[ChatMessage]
    steps: List[AgentStep]
    pending_tool_call: Optional[ToolCall]
    tool_results: List[ToolResult]
    final_answer: Optional[str]
    iteration_count: int
    max_iterations: int
    budget_spent: int
    max_budget: int
    abstained: bool
    error: Optional[str]


class AgentWorkflow:
    """Bounded, multi-step LangGraph agent coordinating reasoning, tool calling, and verification."""

    def __init__(
        self,
        llm: Optional[BaseLLM] = None,
        registry: Optional[ToolRegistry] = None,
        max_iterations: Optional[int] = None,
    ) -> None:
        settings = get_settings()
        self.gateway = ModelGateway()
        self.llm = llm
        self.max_iterations = max_iterations or settings.max_tool_iterations

        if registry is not None:
            self.registry = registry
        else:
            self.registry = ToolRegistry()
            self.registry.register(CalculatorTool())
            self.registry.register(DocumentSearchTool())
            self.registry.register(CSVAnalysisTool())
            self.registry.register(CodebaseSearchTool())

        self.graph = self._build_graph()

    def _format_system_prompt(self) -> str:
        tools = self.registry.list_tools()
        names = ", ".join(t.name for t in tools) if tools else "None"
        descriptions = "\n".join(f"- {t.name}: {t.description}" for t in tools)
        return SYSTEM_PROMPT_TEMPLATE.format(tool_names=names, tool_descriptions=descriptions)

    def _reason_node(self, state: AgentState) -> Dict[str, Any]:
        """Model generation and ReAct trace parsing step."""
        messages = state["messages"]
        if self.llm is not None:
            response = self.llm.chat(messages)
        else:
            response = self.gateway.chat(messages, allow_fallback=True)
        text = response.content.strip()

        steps = list(state["steps"])

        # Check for Final Answer
        if "Final Answer:" in text:
            final_answer = text.split("Final Answer:", 1)[1].strip()
            thought_match = re.search(r"Thought:\s*(.*?)(?=\nFinal Answer:|$)", text, re.DOTALL)
            thought = thought_match.group(1).strip() if thought_match else None
            steps.append(AgentStep(thought=thought))
            return {
                "final_answer": final_answer,
                "pending_tool_call": None,
                "steps": steps,
            }

        # Check for Action and Action Input
        action_match = re.search(r"Action:\s*([a-zA-Z0-9_\-]+)", text)
        action_input_match = re.search(r"Action Input:\s*(.*?)(?=\nObservation:|$)", text, re.DOTALL)
        thought_match = re.search(r"Thought:\s*(.*?)(?=\nAction:|$)", text, re.DOTALL)

        if action_match:
            action_name = action_match.group(1).strip()
            action_input_raw = action_input_match.group(1).strip() if action_input_match else "{}"
            thought = thought_match.group(1).strip() if thought_match else None

            # Parse arguments
            try:
                args = json.loads(action_input_raw)
                if not isinstance(args, dict):
                    args = {"input": args}
            except Exception:
                args = {"expression": action_input_raw, "query": action_input_raw, "pattern": action_input_raw}

            tool_call = ToolCall(name=action_name, arguments=args)
            steps.append(AgentStep(thought=thought, action=action_name, action_input=args))

            return {
                "pending_tool_call": tool_call,
                "steps": steps,
            }

        # Model output text without explicit action or final answer
        return {
            "final_answer": text,
            "pending_tool_call": None,
            "steps": steps,
        }

    def _tool_execution_node(self, state: AgentState) -> Dict[str, Any]:
        """Executes requested tool with loop prevention and error isolation."""
        tool_call = state.get("pending_tool_call")
        iteration = state["iteration_count"] + 1
        messages = list(state["messages"])
        steps = list(state["steps"])
        results = list(state["tool_results"])

        if not tool_call:
            return {"iteration_count": iteration}

        # Prevent duplicate identical tool call loops
        for prev in results:
            if (
                prev.tool_name == tool_call.name
                and state["steps"]
                and state["steps"][-1].action_input == tool_call.arguments
            ):
                observation = "Notice: Duplicate tool call skipped to prevent infinite loop."
                if steps:
                    steps[-1].observation = observation
                messages.append(ChatMessage(role=MessageRole.USER, content=f"Observation: {observation}"))
                return {
                    "iteration_count": iteration,
                    "messages": messages,
                    "steps": steps,
                    "pending_tool_call": None,
                }

        # Execute tool via registry guarded by per-request weighted ToolBudget
        budget = ToolBudget(
            max_budget=state.get("max_budget", self.max_iterations * 2),
            spent=state.get("budget_spent", 0),
        )
        result = self.registry.execute(tool_call, budget=budget)
        results.append(result)

        obs_str = str(result.output) if result.success else f"Tool Error: {result.error}"
        if steps:
            steps[-1].observation = obs_str

        messages.append(
            ChatMessage(
                role=MessageRole.ASSISTANT,
                content=f"Action: {tool_call.name}\nAction Input: {json.dumps(tool_call.arguments)}",
            )
        )
        messages.append(ChatMessage(role=MessageRole.USER, content=f"Observation: {obs_str}"))

        return {
            "messages": messages,
            "steps": steps,
            "tool_results": results,
            "iteration_count": iteration,
            "budget_spent": budget.spent,
            "pending_tool_call": None,
        }

    def _synthesize_node(self, state: AgentState) -> Dict[str, Any]:
        """Finalize answer or set abstention on step exhaustion."""
        if state.get("final_answer"):
            return {}

        return {
            "final_answer": "Agent reached maximum step limit before concluding task.",
            "abstained": True,
        }

    def _should_continue(self, state: AgentState) -> str:
        """Conditional routing edge."""
        if state.get("final_answer"):
            return "synthesize"
        if state.get("iteration_count", 0) >= state.get("max_iterations", 5):
            return "synthesize"
        if state.get("pending_tool_call"):
            return "tool_node"
        return "synthesize"

    def _build_graph(self) -> Any:
        workflow = StateGraph(AgentState)

        workflow.add_node("reason", self._reason_node)
        workflow.add_node("tool_node", self._tool_execution_node)
        workflow.add_node("synthesize", self._synthesize_node)

        workflow.set_entry_point("reason")

        workflow.add_conditional_edges(
            "reason",
            self._should_continue,
            {
                "tool_node": "tool_node",
                "synthesize": "synthesize",
            },
        )
        workflow.add_edge("tool_node", "reason")
        workflow.add_edge("synthesize", END)

        return workflow.compile()

    def run(self, task: str) -> AgentResponse:
        """Execute the LangGraph workflow on a user task."""
        system_content = self._format_system_prompt()
        initial_state: AgentState = {
            "task": task,
            "messages": [
                ChatMessage(role=MessageRole.SYSTEM, content=system_content),
                ChatMessage(role=MessageRole.USER, content=task),
            ],
            "steps": [],
            "pending_tool_call": None,
            "tool_results": [],
            "final_answer": None,
            "iteration_count": 0,
            "max_iterations": self.max_iterations,
            "budget_spent": 0,
            "max_budget": self.max_iterations * 2,
            "abstained": False,
            "error": None,
        }

        final_state = self.graph.invoke(initial_state)

        return AgentResponse(
            output=final_state.get("final_answer") or "No output produced.",
            steps=final_state.get("steps", []),
            metadata={
                "iterations": final_state.get("iteration_count", 0),
                "abstained": final_state.get("abstained", False),
                "tool_results_count": len(final_state.get("tool_results", [])),
            },
        )
