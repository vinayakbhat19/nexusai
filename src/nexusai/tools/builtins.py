"""Built-in default tools for NexusAI."""

from __future__ import annotations

import ast
import operator
from typing import Any

from nexusai.retrieval.base import BaseRetriever
from nexusai.tools.base import BaseTool


class CalculatorTool(BaseTool):
    """Safely evaluates basic mathematical arithmetic expressions."""

    name = "calculator"
    description = "Useful for evaluating basic mathematical arithmetic expressions."
    parameters = {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "Mathematical expression, e.g. '2 + 2' or '(10 * 5) / 2'",
            }
        },
        "required": ["expression"],
    }

    _operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
    }

    def _eval(self, node: ast.AST) -> Any:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        elif isinstance(node, ast.BinOp):
            op = self._operators.get(type(node.op))
            if op is None:
                raise ValueError(f"Unsupported binary operator: {type(node.op).__name__}")
            return op(self._eval(node.left), self._eval(node.right))
        elif isinstance(node, ast.UnaryOp):
            op = self._operators.get(type(node.op))
            if op is None:
                raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
            return op(self._eval(node.operand))
        raise ValueError(f"Unsupported expression node: {type(node).__name__}")

    def run(self, expression: str, **kwargs: Any) -> Any:
        try:
            tree = ast.parse(expression.strip(), mode="eval")
            return self._eval(tree.body)
        except Exception as e:
            return f"Error evaluating expression: {str(e)}"


class KnowledgeSearchTool(BaseTool):
    """Retrieves relevant passages from an indexed knowledge base retriever."""

    name = "knowledge_search"
    description = "Searches the domain knowledge base for documents relevant to a question or query."
    parameters = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The search query string",
            },
            "top_k": {
                "type": "integer",
                "description": "Number of top results to retrieve",
                "default": 3,
            },
        },
        "required": ["query"],
    }

    def __init__(self, retriever: BaseRetriever):
        super().__init__()
        self.retriever = retriever

    def run(self, query: str, top_k: int = 3, **kwargs: Any) -> Any:
        results = self.retriever.retrieve(query=query, top_k=top_k)
        if not results:
            return "No relevant documents found."
        formatted = []
        for i, res in enumerate(results, start=1):
            formatted.append(f"[{i}] (Score: {res.score:.2f})\n{res.document.content}")
        return "\n\n".join(formatted)
