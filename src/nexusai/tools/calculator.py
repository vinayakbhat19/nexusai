"""Safe AST-based arithmetic and mathematical expression evaluator."""

from __future__ import annotations

import ast
import math
import operator
from typing import Any

from nexusai.tools.registry import BaseTool


class CalculatorTool(BaseTool):
    """Safely evaluates mathematical expressions using AST inspection without eval()."""

    name = "calculator"
    description = "Safely evaluates mathematical expressions (e.g. '15 * 4', 'sqrt(144) + 10', '(250 - 30) / 2')."
    parameters = {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "Mathematical expression to evaluate.",
            }
        },
        "required": ["expression"],
    }

    _bin_ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }

    _unary_ops = {
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    _safe_functions = {
        "sqrt": math.sqrt,
        "sin": math.sin,
        "cos": math.cos,
        "tan": math.tan,
        "log": math.log,
        "log10": math.log10,
        "exp": math.exp,
        "abs": abs,
        "round": round,
        "floor": math.floor,
        "ceil": math.ceil,
        "pow": pow,
        "min": min,
        "max": max,
    }

    _safe_constants = {
        "pi": math.pi,
        "e": math.e,
    }

    def _eval(self, node: ast.AST) -> Any:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return node.value
            raise ValueError(f"Unsupported constant type: {type(node.value).__name__}")

        elif isinstance(node, ast.Name):
            if node.id in self._safe_constants:
                return self._safe_constants[node.id]
            raise ValueError(f"Unknown variable or identifier: '{node.id}'")

        elif isinstance(node, ast.BinOp):
            op = self._bin_ops.get(type(node.op))
            if op is None:
                raise ValueError(f"Unsupported binary operator: {type(node.op).__name__}")
            left = self._eval(node.left)
            right = self._eval(node.right)

            # Prevent excessive exponentiation DoS
            if isinstance(node.op, ast.Pow) and (right > 1000 or right < -1000):
                raise ValueError("Exponent exceeds maximum allowed threshold of 1000.")

            return op(left, right)

        elif isinstance(node, ast.UnaryOp):
            op = self._unary_ops.get(type(node.op))
            if op is None:
                raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
            return op(self._eval(node.operand))

        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                fn = self._safe_functions.get(node.func.id)
                if fn is None:
                    raise ValueError(f"Function '{node.func.id}' is not in safe function whitelist.")
                args = [self._eval(a) for a in node.args]
                return fn(*args)
            raise ValueError("Unsupported dynamic function call.")

        raise ValueError(f"Unsupported expression syntax: {type(node).__name__}")

    def run(self, expression: str, **kwargs: Any) -> Any:
        if not expression or not expression.strip():
            raise ValueError("Expression cannot be empty.")

        clean_expr = expression.strip()
        tree = ast.parse(clean_expr, mode="eval")
        result = self._eval(tree.body)

        if isinstance(result, float) and result.is_integer():
            return int(result)
        return round(result, 6) if isinstance(result, float) else result
