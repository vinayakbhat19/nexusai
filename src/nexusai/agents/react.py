"""ReAct (Reasoning and Acting) Agent implementation."""

from __future__ import annotations

import json
import re
from typing import List, Optional

from nexusai.agents.base import AgentResponse, AgentStep, BaseAgent
from nexusai.models.base import BaseLLM, ChatMessage
from nexusai.tools.base import BaseTool
from nexusai.tools.registry import ToolRegistry

REACT_SYSTEM_PROMPT = """You are a helpful assistant with access to tools. Solve problems using this exact format:

Thought: reason about what to do next
Action: the tool to use (one of: {tool_names})
Action Input: valid JSON dictionary of arguments or string
Observation: the result of the action

When you have the final answer:
Thought: I now have the answer
Final Answer: your final response to the user

Available tools:
{tool_descriptions}
"""


class ReActAgent(BaseAgent):
    """Agent implementing the ReAct (Reasoning + Acting) loop."""

    def __init__(
        self,
        llm: BaseLLM,
        tools: Optional[List[BaseTool]] = None,
        tool_registry: Optional[ToolRegistry] = None,
        max_iterations: int = 5,
        system_prompt: Optional[str] = None,
    ):
        self.llm = llm
        self.max_iterations = max_iterations

        if tool_registry is not None:
            self.registry = tool_registry
        else:
            self.registry = ToolRegistry()
            for t in tools or []:
                self.registry.register(t)

        self.system_prompt_template = system_prompt or REACT_SYSTEM_PROMPT

    def _build_system_prompt(self) -> str:
        tools = self.registry.list_tools()
        names = ", ".join(t.name for t in tools) if tools else "None"
        descriptions = "\n".join(f"- {t.name}: {t.description}" for t in tools)
        return self.system_prompt_template.format(
            tool_names=names,
            tool_descriptions=descriptions or "No tools available.",
        )

    def run(self, task: str) -> AgentResponse:
        system_prompt = self._build_system_prompt()
        messages: List[ChatMessage] = [
            ChatMessage.system(system_prompt),
            ChatMessage.user(task),
        ]

        steps: List[AgentStep] = []

        for _ in range(self.max_iterations):
            response = self.llm.chat(messages)
            text = response.content.strip()

            # Check for Final Answer
            if "Final Answer:" in text:
                final_answer = text.split("Final Answer:", 1)[1].strip()
                thought_match = re.search(r"Thought:\s*(.*?)(?=\nFinal Answer:|$)", text, re.DOTALL)
                thought = thought_match.group(1).strip() if thought_match else None
                steps.append(AgentStep(thought=thought))
                return AgentResponse(output=final_answer, steps=steps)

            # Parse ReAct Action pattern
            action_match = re.search(r"Action:\s*([a-zA-Z0-9_\-]+)", text)
            action_input_match = re.search(r"Action Input:\s*(.*?)(?=\nObservation:|$)", text, re.DOTALL)
            thought_match = re.search(r"Thought:\s*(.*?)(?=\nAction:|$)", text, re.DOTALL)

            if action_match:
                action = action_match.group(1).strip()
                action_input_raw = action_input_match.group(1).strip() if action_input_match else "{}"
                thought = thought_match.group(1).strip() if thought_match else None

                # Try parsing JSON input or fallback to string argument
                try:
                    kwargs = json.loads(action_input_raw)
                    if not isinstance(kwargs, dict):
                        kwargs = {"input": kwargs}
                except Exception:
                    kwargs = {"expression": action_input_raw, "query": action_input_raw}

                step = AgentStep(thought=thought, action=action, action_input=kwargs)

                # Execute action
                try:
                    observation = str(self.registry.execute(action, **kwargs))
                except Exception as e:
                    observation = f"Error executing tool {action}: {str(e)}"

                step.observation = observation
                steps.append(step)

                # Add conversation turn
                messages.append(ChatMessage.assistant(text))
                messages.append(ChatMessage.user(f"Observation: {observation}"))
            else:
                # If neither action nor explicit final answer, treat entire text as output
                return AgentResponse(output=text, steps=steps)

        return AgentResponse(
            output="Agent reached maximum iterations without reaching a final answer.",
            steps=steps,
            metadata={"max_iterations_reached": True},
        )
