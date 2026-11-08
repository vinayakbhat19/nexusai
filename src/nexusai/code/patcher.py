"""Safe code patch generation, validation, and explicit user approval application."""

from __future__ import annotations

import difflib
import logging
from pathlib import Path
from typing import Any, Dict, Optional

from nexusai.db.repository import get_repository

logger = logging.getLogger(__name__)


class CodePatcher:
    """Manages diff generation, validation, and safe atomic patch execution with explicit approval."""

    @classmethod
    def generate_patch(
        cls,
        user_id: str,
        target_file: str,
        original_content: str,
        patched_content: str,
        title: str,
        description: Optional[str] = None,
        workspace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Compute unified diff and record a proposed patch awaiting approval."""
        orig_lines = original_content.splitlines(keepends=True)
        patched_lines = patched_content.splitlines(keepends=True)

        diff_lines = list(
            difflib.unified_diff(
                orig_lines,
                patched_lines,
                fromfile=f"a/{target_file}",
                tofile=f"b/{target_file}",
            )
        )
        diff_text = "".join(diff_lines)

        repo = get_repository()
        patch_record = repo.create_code_patch(
            user_id=user_id,
            title=title,
            target_file=target_file,
            original_content=original_content,
            patched_content=patched_content,
            diff=diff_text,
            description=description,
            workspace_id=workspace_id,
        )
        return patch_record

    @classmethod
    def apply_patch(
        cls,
        patch_id: str,
        user_id: str,
        workspace_root: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Explicitly approve and apply a proposed patch to disk safely."""
        repo = get_repository()
        patch = repo.get_code_patch(patch_id, user_id=user_id)
        if not patch:
            raise ValueError(f"Patch '{patch_id}' not found or unauthorized.")

        if patch["status"] == "applied":
            return {
                "patch_id": patch_id,
                "status": "already_applied",
                "message": "Patch has already been applied.",
            }

        # Determine target file absolute path
        target_file = patch["target_file"]
        if workspace_root:
            base_dir = Path(workspace_root).resolve()
        elif patch.get("workspace_id"):
            ws = repo.get_workspace(patch["workspace_id"], user_id=user_id)
            base_dir = Path(ws["root_path"]).resolve() if ws else Path(".").resolve()
        else:
            base_dir = Path(".").resolve()

        resolved_target = (base_dir / target_file).resolve()

        # Security check: Prevent directory traversal outside workspace root
        if not str(resolved_target).startswith(str(base_dir)):
            raise PermissionError(f"Target file path '{target_file}' escapes authorized workspace root '{base_dir}'.")

        # Ensure parent directory exists
        resolved_target.parent.mkdir(parents=True, exist_ok=True)

        # Write new content atomically
        temp_file = resolved_target.with_suffix(f"{resolved_target.suffix}.tmp")
        try:
            temp_file.write_text(patch["patched_content"], encoding="utf-8")
            temp_file.replace(resolved_target)
        except Exception as e:
            if temp_file.exists():
                temp_file.unlink()
            raise RuntimeError(f"Failed to apply patch to {resolved_target}: {e}") from e

        # Mark as applied
        repo.update_patch_status(patch_id, user_id, "applied")

        return {
            "patch_id": patch_id,
            "target_file": target_file,
            "status": "applied",
            "message": f"Successfully applied patch to {target_file}",
        }

