"""Codebase search and inspection tool restricted to an allowed repository root."""

from __future__ import annotations

import fnmatch
from pathlib import Path
from typing import Any, Dict, List, Optional

from nexusai.config import get_settings
from nexusai.tools.registry import BaseTool

IGNORED_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", "dist", "build", ".pytest_cache"}


class CodebaseSearchTool(BaseTool):
    """Safely searches, lists, and reads source files within an approved repository root."""

    name = "codebase_search"
    description = (
        "Search or inspect source code in the repository. Operations: 'find_files' (glob search), "
        "'search_text' (find string in files), 'read_file' (inspect lines of a file)."
    )
    parameters = {
        "type": "object",
        "properties": {
            "operation": {
                "type": "string",
                "enum": ["find_files", "search_text", "read_file"],
                "description": "Codebase operation to perform.",
            },
            "pattern": {
                "type": "string",
                "description": "File glob pattern (e.g. '*.py') or search text.",
            },
            "file_path": {
                "type": "string",
                "description": "Relative file path for 'read_file'.",
            },
            "start_line": {
                "type": "integer",
                "description": "Starting line number for 'read_file' (1-indexed).",
                "default": 1,
            },
            "end_line": {
                "type": "integer",
                "description": "Ending line number for 'read_file'.",
            },
        },
        "required": ["operation"],
    }

    def __init__(self, repo_root: Optional[Path | str] = None) -> None:
        settings = get_settings()
        self.repo_root = Path(repo_root or settings.allowed_repo_root).resolve()

    def _safe_path(self, relative_path: str) -> Path:
        """Resolve path and verify containment within repo root."""
        path = (self.repo_root / relative_path).resolve()
        try:
            path.relative_to(self.repo_root)
        except ValueError:
            raise PermissionError(f"Access denied: Path '{relative_path}' attempts directory traversal.")
        return path

    def _should_skip(self, path: Path) -> bool:
        """Determine if directory or file should be skipped."""
        parts = path.parts
        return any(ignored in parts for ignored in IGNORED_DIRS)

    def run(
        self,
        operation: str,
        pattern: Optional[str] = None,
        file_path: Optional[str] = None,
        start_line: int = 1,
        end_line: Optional[int] = None,
        max_matches: int = 20,
        **kwargs: Any,
    ) -> Any:
        if operation == "find_files":
            glob_pat = pattern or "*.*"
            matches: List[str] = []
            for p in self.repo_root.rglob("*"):
                if p.is_file() and not self._should_skip(p):
                    rel = str(p.relative_to(self.repo_root))
                    if fnmatch.fnmatch(p.name, glob_pat) or fnmatch.fnmatch(rel, glob_pat):
                        matches.append(rel)
                        if len(matches) >= max_matches:
                            break
            return {"pattern": glob_pat, "matches_count": len(matches), "files": matches}

        elif operation == "search_text":
            if not pattern:
                raise ValueError("Operation 'search_text' requires 'pattern'.")

            results: List[Dict[str, Any]] = []
            query_lower = pattern.lower()

            for p in self.repo_root.rglob("*.py"):
                if self._should_skip(p) or not p.is_file():
                    continue

                try:
                    lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
                    for line_num, line in enumerate(lines, start=1):
                        if query_lower in line.lower():
                            results.append(
                                {
                                    "file": str(p.relative_to(self.repo_root)),
                                    "line": line_num,
                                    "content": line.strip()[:120],
                                }
                            )
                            if len(results) >= max_matches:
                                break
                except Exception:
                    continue

                if len(results) >= max_matches:
                    break

            return {"query": pattern, "matches_count": len(results), "matches": results}

        elif operation == "read_file":
            if not file_path:
                raise ValueError("Operation 'read_file' requires 'file_path'.")

            target = self._safe_path(file_path)
            if not target.is_file():
                raise FileNotFoundError(f"File '{file_path}' not found in repository.")

            lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
            s_idx = max(0, start_line - 1)
            e_idx = min(len(lines), end_line if end_line is not None else s_idx + 100)

            # Cap read slice to 200 lines
            if (e_idx - s_idx) > 200:
                e_idx = s_idx + 200

            selected_lines = lines[s_idx:e_idx]
            numbered = [f"{s_idx + i + 1:4d} | {line_content}" for i, line_content in enumerate(selected_lines)]

            return {
                "file": file_path,
                "start_line": s_idx + 1,
                "end_line": e_idx,
                "total_file_lines": len(lines),
                "content": "\n".join(numbered),
            }

        raise ValueError(f"Unknown operation '{operation}'. Supported: find_files, search_text, read_file.")
