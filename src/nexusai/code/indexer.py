"""Incremental repository indexer respecting .gitignore, exclusions, and secret filtering."""

from __future__ import annotations

import fnmatch
import hashlib
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from nexusai.code.parser import CodeParser
from nexusai.code.secret_filter import contains_secret
from nexusai.db.repository import get_repository

logger = logging.getLogger(__name__)

DEFAULT_EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "dist",
    "build",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".gemini",
    ".idea",
    ".vscode",
    "coverage",
    ".next",
    ".turbo",
}

DEFAULT_EXCLUDED_EXTS = {
    ".pyc",
    ".pyo",
    ".pyd",
    ".so",
    ".dll",
    ".exe",
    ".bin",
    ".pem",
    ".key",
    ".cert",
    ".crt",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".ico",
    ".svg",
    ".zip",
    ".tar",
    ".gz",
    ".sqlite",
    ".sqlite3",
    ".db",
}

SUPPORTED_CODE_EXTENSIONS = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".json",
    ".md",
    ".yaml",
    ".yml",
    ".toml",
    ".sql",
    ".sh",
    ".html",
    ".css",
}


def _load_gitignore(root_dir: Path) -> List[str]:
    """Parse .gitignore patterns if available in root_dir."""
    gitignore_path = root_dir / ".gitignore"
    patterns: List[str] = []
    if gitignore_path.is_file():
        try:
            with open(gitignore_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        patterns.append(line.rstrip("/"))
        except Exception as e:
            logger.debug(f"Failed to read .gitignore: {e}")
    return patterns


def is_ignored(rel_path_str: str, gitignore_patterns: List[str]) -> bool:
    """Return True if relative path matches default exclusions or gitignore rules."""
    parts = Path(rel_path_str).parts
    for part in parts:
        if part in DEFAULT_EXCLUDED_DIRS:
            return True
        if part.startswith(".env"):
            return True

    # Check gitignore patterns
    for pat in gitignore_patterns:
        if fnmatch.fnmatch(rel_path_str, pat) or fnmatch.fnmatch(parts[-1], pat):
            return True
        if any(fnmatch.fnmatch(p, pat) for p in parts):
            return True
    return False


class RepositoryIndexer:
    """Indexes workspaces incrementally with symbol extraction, dependency graph, and secret filtering."""

    def __init__(self, root_path: str, user_id: str, workspace_name: Optional[str] = None) -> None:
        self.root_path = Path(root_path).resolve()
        self.user_id = user_id
        self.workspace_name = workspace_name or self.root_path.name
        self.repo = get_repository()

    def index(self, force_reindex: bool = False) -> Dict[str, Any]:
        """Perform incremental indexing of the repository workspace."""
        if not self.root_path.exists() or not self.root_path.is_dir():
            raise FileNotFoundError(f"Workspace path does not exist: {self.root_path}")

        # 1. Create or get workspace record
        workspace = self.repo.create_or_get_workspace(
            user_id=self.user_id,
            name=self.workspace_name,
            root_path=str(self.root_path),
        )
        workspace_id = workspace["id"]
        gitignore_patterns = _load_gitignore(self.root_path)

        # 2. Discover all candidate files
        current_rel_paths: Set[str] = set()
        files_indexed = 0
        files_skipped_cached = 0
        total_symbols_indexed = 0

        for file_path in self.root_path.rglob("*"):
            if not file_path.is_file():
                continue

            rel_path = file_path.relative_to(self.root_path)
            rel_str = str(rel_path).replace("\\", "/")

            if is_ignored(rel_str, gitignore_patterns):
                continue

            suffix = file_path.suffix.lower()
            if suffix in DEFAULT_EXCLUDED_EXTS or suffix not in SUPPORTED_CODE_EXTENSIONS:
                continue

            current_rel_paths.add(rel_str)

            # Compute content SHA-256
            try:
                raw_bytes = file_path.read_bytes()
            except Exception as e:
                logger.warning(f"Could not read {file_path}: {e}")
                continue

            content_hash = hashlib.sha256(raw_bytes).hexdigest()
            file_size = len(raw_bytes)

            # Check incremental cache
            if not force_reindex:
                existing = self.repo.get_code_file(workspace_id, rel_str)
                if existing and existing.get("content_hash") == content_hash:
                    files_skipped_cached += 1
                    total_symbols_indexed += len(existing.get("symbols", []))
                    continue

            # Read text and check secret filter
            try:
                content_text = raw_bytes.decode("utf-8", errors="replace")
            except Exception:
                continue

            line_count = len(content_text.splitlines())

            # Detect secrets - omit sensitive files
            if contains_secret(content_text):
                logger.info(f"Skipping indexing {rel_str} due to detected secret or credentials")
                continue

            # Parse symbols and dependencies
            symbols, dependencies = CodeParser.parse_file(rel_str, content_text)
            total_symbols_indexed += len(symbols)

            # Upsert into repository
            self.repo.upsert_code_file(
                workspace_id=workspace_id,
                relative_path=rel_str,
                content_hash=content_hash,
                language=suffix.lstrip("."),
                symbols=symbols,
                dependencies=dependencies,
                file_size=file_size,
                line_count=line_count,
            )
            files_indexed += 1

        # 3. Prune deleted files
        pruned_count = self.repo.delete_code_files_not_in(workspace_id, list(current_rel_paths))

        # 4. Update workspace statistics
        total_files = len(current_rel_paths)
        self.repo.update_workspace_stats(
            workspace_id=workspace_id,
            total_files=total_files,
            total_symbols=total_symbols_indexed,
            status="indexed",
        )

        return {
            "workspace_id": workspace_id,
            "root_path": str(self.root_path),
            "total_files": total_files,
            "files_indexed": files_indexed,
            "files_cached": files_skipped_cached,
            "files_pruned": pruned_count,
            "total_symbols": total_symbols_indexed,
            "status": "indexed",
        }

