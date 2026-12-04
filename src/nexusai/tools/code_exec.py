"""Hardened Docker-sandboxed Python code execution tool (fail-closed, no network, read-only FS)."""

from __future__ import annotations

import subprocess
from typing import Any, Dict, List

from nexusai.tools.registry import BaseTool

MAX_OUTPUT_CHARS = 4096


class CodeExecTool(BaseTool):
    """Execute short Python snippets strictly inside an isolated Docker container."""

    name: str = "code_exec"
    description: str = (
        "Run a Python snippet inside an isolated Docker sandbox (--network=none, --read-only, capped CPU/RAM). "
        "Does not access workspace files or external networks."
    )
    parameters: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "description": "Python code snippet to execute inside the sandbox",
            },
        },
        "required": ["code"],
    }

    def __init__(self, image: str = "python:3.11-slim", timeout_seconds: int = 10) -> None:
        self.image = image
        self.timeout_seconds = max(1, min(timeout_seconds, 30))

    def build_docker_command(self, code: str) -> List[str]:
        """Construct an unprivileged, resource-capped, networkless Docker invocation."""
        return [
            "docker",
            "run",
            "--rm",
            "--network=none",
            "--read-only",
            "--memory=128m",
            "--cpus=0.5",
            "--pids-limit=32",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            self.image,
            "python",
            "-I",
            "-c",
            code,
        ]

    def run(self, code: str = "", **kwargs: Any) -> Dict[str, Any]:
        snippet = (code or "").strip()
        if not snippet:
            raise ValueError("Code snippet cannot be empty.")

        cmd = self.build_docker_command(snippet)
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except FileNotFoundError as e:
            raise RuntimeError("Docker sandbox unavailable: 'docker' binary not found.") from e
        except subprocess.TimeoutExpired as e:
            raise TimeoutError(f"Sandboxed code execution timed out after {self.timeout_seconds}s.") from e

        stdout = (proc.stdout or "")[:MAX_OUTPUT_CHARS]
        stderr = (proc.stderr or "")[:MAX_OUTPUT_CHARS]

        if proc.returncode != 0 and "Cannot connect to the Docker daemon" in stderr:
            raise RuntimeError("Docker sandbox unavailable: daemon is not running.")

        return {
            "exit_code": proc.returncode,
            "stdout": stdout,
            "stderr": stderr,
        }
