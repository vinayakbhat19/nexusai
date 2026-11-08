"""Multi-language AST and Tree-sitter code parser for Python, TypeScript, and JavaScript."""

from __future__ import annotations

import ast
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Tree-sitter parser cache
_TS_PARSER = None
_JS_PARSER = None


def _get_ts_parser():
    global _TS_PARSER
    if _TS_PARSER is None:
        try:
            from tree_sitter_languages import get_parser

            _TS_PARSER = get_parser("typescript")
        except Exception as e:
            logger.warning(f"Could not load tree-sitter typescript parser: {e}")
            _TS_PARSER = False
    return _TS_PARSER if _TS_PARSER is not False else None


def _get_js_parser():
    global _JS_PARSER
    if _JS_PARSER is None:
        try:
            from tree_sitter_languages import get_parser

            _JS_PARSER = get_parser("javascript")
        except Exception as e:
            logger.warning(f"Could not load tree-sitter javascript parser: {e}")
            _JS_PARSER = False
    return _JS_PARSER if _JS_PARSER is not False else None


class CodeParser:
    """Extracts symbols (functions, classes, methods, interfaces) and dependencies across supported languages."""

    @classmethod
    def parse_file(cls, filename: str, content: str) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Parse source file based on extension and return (symbols, dependencies)."""
        lower = filename.lower()
        if lower.endswith(".py"):
            return cls.parse_python(content)
        elif lower.endswith((".ts", ".tsx")):
            return cls.parse_typescript(content)
        elif lower.endswith((".js", ".jsx", ".mjs", ".cjs")):
            return cls.parse_javascript(content)
        else:
            return cls._generic_parse(content)

    @classmethod
    def parse_python(cls, content: str) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Extract Python classes, functions, async functions, docstrings, and imports using ast."""
        symbols: List[Dict[str, Any]] = []
        dependencies: List[str] = []

        try:
            tree = ast.parse(content)
        except SyntaxError:
            return cls._regex_python_parse(content)

        # 1. Imports
        for node in ast.iter_child_nodes(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    dependencies.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    dependencies.append(node.module)

        # 2. Classes and Functions
        for node in ast.iter_child_nodes(tree):
            if isinstance(node, ast.ClassDef):
                docstring = ast.get_docstring(node) or ""
                bases = [ast.unparse(b) for b in node.bases] if hasattr(ast, "unparse") else []
                symbols.append(
                    {
                        "name": node.name,
                        "kind": "class",
                        "line_start": node.lineno,
                        "line_end": getattr(node, "end_lineno", node.lineno),
                        "docstring": docstring[:200],
                        "signature": f"class {node.name}({', '.join(bases)})" if bases else f"class {node.name}",
                    }
                )
                # Methods within class
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        method_doc = ast.get_docstring(child) or ""
                        args_list = [a.arg for a in child.args.args]
                        symbols.append(
                            {
                                "name": f"{node.name}.{child.name}",
                                "kind": "method",
                                "line_start": child.lineno,
                                "line_end": getattr(child, "end_lineno", child.lineno),
                                "docstring": method_doc[:200],
                                "signature": f"def {child.name}({', '.join(args_list)})",
                            }
                        )

            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                docstring = ast.get_docstring(node) or ""
                args_list = [a.arg for a in node.args.args]
                is_async = isinstance(node, ast.AsyncFunctionDef)
                symbols.append(
                    {
                        "name": node.name,
                        "kind": "async_function" if is_async else "function",
                        "line_start": node.lineno,
                        "line_end": getattr(node, "end_lineno", node.lineno),
                        "docstring": docstring[:200],
                        "signature": f"{'async ' if is_async else ''}def {node.name}({', '.join(args_list)})",
                    }
                )

        return symbols, sorted(list(set(dependencies)))

    @classmethod
    def _regex_python_parse(cls, content: str) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Fallback regex parser for Python files with syntax errors."""
        symbols = []
        dependencies = []
        lines = content.splitlines()

        for idx, line in enumerate(lines, 1):
            class_m = re.match(r"^\s*class\s+([a-zA-Z_0-9]+)", line)
            if class_m:
                symbols.append({"name": class_m.group(1), "kind": "class", "line_start": idx, "line_end": idx})
            func_m = re.match(r"^\s*(?:async\s+)?def\s+([a-zA-Z_0-9]+)", line)
            if func_m:
                symbols.append({"name": func_m.group(1), "kind": "function", "line_start": idx, "line_end": idx})
            imp_m = re.match(r"^\s*(?:from\s+([a-zA-Z_0-9.]+)\s+import|import\s+([a-zA-Z_0-9.]+))", line)
            if imp_m:
                dependencies.append(imp_m.group(1) or imp_m.group(2))

        return symbols, sorted(list(set(dependencies)))

    @classmethod
    def parse_typescript(cls, content: str) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Parse TypeScript file using tree-sitter with regex fallback."""
        parser = _get_ts_parser()
        if not parser:
            return cls._regex_ts_js_parse(content, is_ts=True)

        symbols: List[Dict[str, Any]] = []
        dependencies: List[str] = []
        code_bytes = content.encode("utf-8")

        try:
            tree = parser.parse(code_bytes)

            def walk(node):
                if node.type in (
                    "function_declaration",
                    "class_declaration",
                    "method_definition",
                    "interface_declaration",
                    "type_alias_declaration",
                ):
                    name = ""
                    for child in node.children:
                        if child.type in ("identifier", "type_identifier", "property_identifier"):
                            name = code_bytes[child.start_byte : child.end_byte].decode("utf-8", errors="replace")
                            break
                    if name:
                        kind_map = {
                            "function_declaration": "function",
                            "class_declaration": "class",
                            "method_definition": "method",
                            "interface_declaration": "interface",
                            "type_alias_declaration": "type",
                        }
                        symbols.append(
                            {
                                "name": name,
                                "kind": kind_map.get(node.type, "symbol"),
                                "line_start": node.start_point[0] + 1,
                                "line_end": node.end_point[0] + 1,
                            }
                        )

                elif node.type == "import_statement":
                    for child in node.children:
                        if child.type == "string":
                            raw = code_bytes[child.start_byte : child.end_byte].decode("utf-8", errors="replace")
                            dep = raw.strip("'\"")
                            dependencies.append(dep)

                for child in node.children:
                    walk(child)

            walk(tree.root_node)
            return symbols, sorted(list(set(dependencies)))
        except Exception:
            return cls._regex_ts_js_parse(content, is_ts=True)

    @classmethod
    def parse_javascript(cls, content: str) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Parse JavaScript file using tree-sitter with regex fallback."""
        parser = _get_js_parser()
        if not parser:
            return cls._regex_ts_js_parse(content, is_ts=False)

        symbols: List[Dict[str, Any]] = []
        dependencies: List[str] = []
        code_bytes = content.encode("utf-8")

        try:
            tree = parser.parse(code_bytes)

            def walk(node):
                if node.type in ("function_declaration", "class_declaration", "method_definition"):
                    name = ""
                    for child in node.children:
                        if child.type in ("identifier", "property_identifier"):
                            name = code_bytes[child.start_byte : child.end_byte].decode("utf-8", errors="replace")
                            break
                    if name:
                        kind_map = {
                            "function_declaration": "function",
                            "class_declaration": "class",
                            "method_definition": "method",
                        }
                        symbols.append(
                            {
                                "name": name,
                                "kind": kind_map.get(node.type, "symbol"),
                                "line_start": node.start_point[0] + 1,
                                "line_end": node.end_point[0] + 1,
                            }
                        )

                elif node.type == "import_statement":
                    for child in node.children:
                        if child.type == "string":
                            raw = code_bytes[child.start_byte : child.end_byte].decode("utf-8", errors="replace")
                            dep = raw.strip("'\"")
                            dependencies.append(dep)

                for child in node.children:
                    walk(child)

            walk(tree.root_node)
            return symbols, sorted(list(set(dependencies)))
        except Exception:
            return cls._regex_ts_js_parse(content, is_ts=False)

    @classmethod
    def _regex_ts_js_parse(cls, content: str, is_ts: bool = True) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Fallback regex parser for TS/JS."""
        symbols = []
        dependencies = []
        lines = content.splitlines()

        for idx, line in enumerate(lines, 1):
            # Classes & interfaces
            class_m = re.match(r"^\s*(?:export\s+)?class\s+([a-zA-Z_0-9]+)", line)
            if class_m:
                symbols.append({"name": class_m.group(1), "kind": "class", "line_start": idx, "line_end": idx})
            if is_ts:
                iface_m = re.match(r"^\s*(?:export\s+)?interface\s+([a-zA-Z_0-9]+)", line)
                if iface_m:
                    symbols.append(
                        {"name": iface_m.group(1), "kind": "interface", "line_start": idx, "line_end": idx}
                    )

            # Functions
            func_m = re.match(r"^\s*(?:export\s+)?(?:async\s+)?function\s+([a-zA-Z_0-9]+)", line)
            if func_m:
                symbols.append({"name": func_m.group(1), "kind": "function", "line_start": idx, "line_end": idx})

            # Imports
            imp_m = re.search(r"""(?:import|require)\s*\(?['"]([^'"]+)['"]\)?""", line)
            if imp_m:
                dependencies.append(imp_m.group(1))

        return symbols, sorted(list(set(dependencies)))

    @classmethod
    def _generic_parse(cls, content: str) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Generic fallback for unparsed code files."""
        return [], []

