"""Code intelligence analyzer supporting selected-code analysis, code review, and repository architecture."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from nexusai.code.parser import CodeParser
from nexusai.code.patcher import CodePatcher
from nexusai.code.secret_filter import mask_secrets
from nexusai.db.repository import get_repository
from nexusai.models.providers import ModelGateway
from nexusai.schemas import ChatMessage, MessageRole

logger = logging.getLogger(__name__)

CODE_SYSTEM_PROMPT = """You are Foxy 3.8B, an expert software engineer and code intelligence assistant.
Analyze the provided code carefully and provide clear, precise, and actionable engineering recommendations.
Use Markdown formatting with code blocks, line numbers, and explicit explanations.
Do not hallucinate imports or libraries. Respect idiomatic practices for the language.
"""


class CodeAnalyzer:
    """Provides selected-code analysis, code reviews, automated tests, and architecture explanations."""

    def __init__(self, gateway: Optional[ModelGateway] = None) -> None:
        self.gateway = gateway or ModelGateway()
        self.repo = get_repository()

    def analyze_snippet(
        self,
        code: str,
        task: str = "explain",
        filename: Optional[str] = None,
        context: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Analyze a selected snippet of code without requiring complete repository indexing."""
        safe_code = mask_secrets(code)
        lang_hint = f"in file `{filename}`" if filename else ""

        task_instructions = {
            "explain": f"Explain what the following code {lang_hint} does, its control flow, and its purpose.",
            "find_bugs": f"Identify potential bugs, edge-case failures, race conditions, or unhandled errors in this code {lang_hint}. Explain how to fix them.",
            "optimize": f"Identify performance bottlenecks, memory overhead, or algorithmic inefficiencies in this code {lang_hint} and suggest concrete optimizations.",
            "generate_tests": f"Write comprehensive unit tests with test fixtures and edge cases for this code {lang_hint}.",
            "refactor": f"Refactor this code {lang_hint} to be cleaner, more modular, maintainable, and type-safe. Provide the complete refactored version.",
            "explain_architecture": f"Explain the architectural pattern, component hierarchy, and design principles demonstrated in this code {lang_hint}.",
        }

        instruction = task_instructions.get(task, task_instructions["explain"])
        context_block = f"\nSurrounding Context:\n```\n{context}\n```\n" if context else ""

        prompt = f"""Task: {instruction}
{context_block}
Code to analyze:
```
{safe_code}
```
"""
        messages = [
            ChatMessage(role=MessageRole.SYSTEM, content=CODE_SYSTEM_PROMPT),
            ChatMessage(role=MessageRole.USER, content=prompt),
        ]

        response = self.gateway.chat(messages)
        symbols, dependencies = CodeParser.parse_file(filename or "snippet.py", safe_code)

        return {
            "task": task,
            "filename": filename,
            "analysis": response.content,
            "symbols_found": len(symbols),
            "dependencies": dependencies,
            "model_used": response.model,
            "latency_ms": response.latency_ms,
        }

    def review_code(
        self,
        code: str,
        filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Perform a rigorous code review covering bugs, security vulnerabilities, and code quality."""
        safe_code = mask_secrets(code)
        prompt = f"""Perform a comprehensive code review of `{filename or 'source code'}`.
Evaluate:
1. Security Vulnerabilities (e.g., injections, insecure deserialization, secret leakage, traversal)
2. Bug Risks & Edge Cases (e.g., null pointers, off-by-one, unhandled exceptions, race conditions)
3. Performance & Resource Efficiency
4. Code Cleanliness & Best Practices

Code:
```
{safe_code}
```

Format your review with clear findings categorized as:
- [CRITICAL]: Must-fix issues.
- [WARNING]: Potential bugs or performance hazards.
- [SUGGESTION]: Code quality, readability, or typing enhancements.
"""
        messages = [
            ChatMessage(role=MessageRole.SYSTEM, content=CODE_SYSTEM_PROMPT),
            ChatMessage(role=MessageRole.USER, content=prompt),
        ]

        response = self.gateway.chat(messages)
        return {
            "filename": filename,
            "review": response.content,
            "model_used": response.model,
            "latency_ms": response.latency_ms,
        }

    def analyze_workspace(
        self,
        workspace_id: str,
        user_id: str,
        query: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Analyze overall workspace architecture, dependency relationships, and symbols."""
        workspace = self.repo.get_workspace(workspace_id, user_id=user_id)
        if not workspace:
            raise ValueError(f"Workspace '{workspace_id}' not found or unauthorized.")

        files = self.repo.list_code_files(workspace_id)
        symbols = self.repo.get_workspace_symbols(workspace_id, query=query)

        # Build dependency graph
        file_list_summary = []
        for f in files[:40]:  # Limit context footprint
            file_list_summary.append(f"- `{f['relative_path']}` ({f['language']}, {f['line_count']} lines)")

        files_text = "\n".join(file_list_summary)
        symbols_sample = [f"{s.get('kind', 'sym')} {s.get('name')} in `{s.get('file')}`" for s in symbols[:30]]
        symbols_text = "\n".join(symbols_sample)

        prompt = f"""Explain the high-level architecture and structure of workspace '{workspace['name']}'.
Total indexed files: {workspace['total_files']}
Total symbols: {workspace['total_symbols']}

Key Files:
{files_text}

Key Symbols:
{symbols_text}

User Inquiry: {query or 'Provide an architectural overview, main entry points, and component relationships.'}
"""
        messages = [
            ChatMessage(role=MessageRole.SYSTEM, content=CODE_SYSTEM_PROMPT),
            ChatMessage(role=MessageRole.USER, content=prompt),
        ]

        response = self.gateway.chat(messages)
        return {
            "workspace_id": workspace_id,
            "workspace_name": workspace["name"],
            "total_files": workspace["total_files"],
            "total_symbols": workspace["total_symbols"],
            "architecture_analysis": response.content,
            "symbols_sample_count": len(symbols_sample),
            "model_used": response.model,
        }

    def propose_patch(
        self,
        user_id: str,
        target_file: str,
        original_code: str,
        instructions: str,
        workspace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Propose a concrete code modification diff based on instructions, awaiting user approval."""
        prompt = f"""You are modifying `{target_file}`.
Original Code:
```
{original_code}
```

Instructions: {instructions}

Provide the complete updated file content within a single ```code block.
Do not leave placeholders or omit sections.
"""
        messages = [
            ChatMessage(role=MessageRole.SYSTEM, content=CODE_SYSTEM_PROMPT),
            ChatMessage(role=MessageRole.USER, content=prompt),
        ]
        response = self.gateway.chat(messages)

        # Extract patched code from response
        content = response.content
        code_blocks = [block.strip() for block in content.split("```") if block.strip()]
        if len(code_blocks) >= 2:
            # Drop language identifier if present
            patched_code = code_blocks[1]
            if "\n" in patched_code:
                first_line, rest = patched_code.split("\n", 1)
                if first_line.strip().isalnum():
                    patched_code = rest
        else:
            patched_code = content.strip()

        patch_record = CodePatcher.generate_patch(
            user_id=user_id,
            target_file=target_file,
            original_content=original_code,
            patched_content=patched_code,
            title=f"Update {target_file}: {instructions[:50]}",
            description=instructions,
            workspace_id=workspace_id,
        )
        return patch_record

