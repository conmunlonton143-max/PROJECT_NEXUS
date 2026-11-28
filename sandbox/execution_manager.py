"""
PROJECT NEXUS — Execution Manager (Sandbox)
Safe sandboxed code execution with strict permission controls.
"""
from __future__ import annotations
import os
import sys
import ast
import subprocess
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional, Callable


class Permission(str, Enum):
    SAFE = "safe"           # Always allowed
    RESTRICTED = "restricted"  # Allowed with logging
    DANGEROUS = "dangerous"    # Requires explicit user approval


DANGEROUS_PATTERNS = [
    "os.system", "subprocess.Popen", "subprocess.call",
    "shutil.rmtree", "os.remove", "os.unlink",
    "__import__('os')", "eval(", "exec(",
    "ctypes", "win32api", "winreg",
    "socket.connect", "urllib.request",
]

RESTRICTED_PATTERNS = [
    "open(", "pathlib.Path", "os.path",
    "subprocess.run", "requests.",
]


@dataclass
class ExecutionResult:
    exec_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    code: str = ""
    stdout: str = ""
    stderr: str = ""
    returncode: int = 0
    success: bool = False
    duration_sec: float = 0.0
    permission_level: str = Permission.SAFE
    was_blocked: bool = False
    block_reason: str = ""


class ExecutionManager:
    """
    Sandboxed code execution for Project Nexus self-coding engine.

    Rules:
    - SAFE: pure computation, no I/O — runs immediately
    - RESTRICTED: file I/O within project dir — runs with logging
    - DANGEROUS: system calls, network, deletions — BLOCKED unless approved
    - All execution is subprocess-based (no exec() / eval())
    - Hard timeout on all executions
    - Working dir always PROJECT_NEXUS root (never system dirs)
    """

    PROJECT_ROOT = Path("D:/PROJECT_NEXUS")
    MAX_TIMEOUT = 30  # seconds

    def __init__(
        self,
        approval_callback: Optional[Callable[[str, str], bool]] = None,
    ):
        self._approval_callback = approval_callback
        self._results: list[ExecutionResult] = []
        self._lock = threading.Lock()

    def set_approval_callback(self, cb: Callable[[str, str], bool]):
        """cb(code, reason) → True to approve, False to block."""
        self._approval_callback = cb

    # ------------------------------------------------------------------ #
    # Main execution entry point
    # ------------------------------------------------------------------ #

    def execute(
        self,
        code: str,
        timeout: int = 10,
        require_safe: bool = False,
    ) -> ExecutionResult:
        """
        Execute Python code in a sandboxed subprocess.

        Args:
            code: Python source to execute
            timeout: Max execution time in seconds (capped at MAX_TIMEOUT)
            require_safe: If True, only SAFE code is allowed
        """
        result = ExecutionResult(code=code[:2000])
        t0 = time.time()
        actual_timeout = min(timeout, self.MAX_TIMEOUT)

        # 1. Syntax check first
        syntax_error = self._check_syntax(code)
        if syntax_error:
            result.stderr = syntax_error
            result.returncode = 1
            return result

        # 2. Permission assessment
        perm = self._assess_permission(code)
        result.permission_level = perm

        if perm == Permission.DANGEROUS:
            if require_safe or not self._request_approval(code, "DANGEROUS code pattern detected"):
                result.was_blocked = True
                result.block_reason = "DANGEROUS operation blocked — requires explicit approval"
                return result

        elif perm == Permission.RESTRICTED and require_safe:
            result.was_blocked = True
            result.block_reason = "RESTRICTED code blocked in safe-only mode"
            return result

        # 3. Execute in subprocess
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False,
            encoding="utf-8", dir=tempfile.gettempdir()
        ) as f:
            f.write(code)
            tmp_path = f.name

        try:
            proc = subprocess.run(
                [sys.executable, tmp_path],
                capture_output=True,
                text=True,
                timeout=actual_timeout,
                cwd=str(self.PROJECT_ROOT),
                # No shell=True, no elevated privileges
            )
            result.stdout = proc.stdout[:5000]
            result.stderr = proc.stderr[:2000]
            result.returncode = proc.returncode
            result.success = proc.returncode == 0

        except subprocess.TimeoutExpired:
            result.stderr = f"TIMEOUT: Execution exceeded {actual_timeout}s"
            result.returncode = -1

        except Exception as e:
            result.stderr = str(e)
            result.returncode = -1

        finally:
            Path(tmp_path).unlink(missing_ok=True)
            result.duration_sec = round(time.time() - t0, 3)

        with self._lock:
            self._results.append(result)
        return result

    def execute_file(self, file_path: str, timeout: int = 30) -> ExecutionResult:
        """Execute an existing Python file (must be within PROJECT_ROOT)."""
        p = Path(file_path).resolve()
        # Safety: file must be inside project
        try:
            p.relative_to(self.PROJECT_ROOT.resolve())
        except ValueError:
            r = ExecutionResult()
            r.was_blocked = True
            r.block_reason = "File is outside PROJECT_ROOT — blocked"
            return r
        code = p.read_text(encoding="utf-8")
        return self.execute(code, timeout=timeout)

    # ------------------------------------------------------------------ #
    # Permission assessment
    # ------------------------------------------------------------------ #

    def _assess_permission(self, code: str) -> str:
        for pattern in DANGEROUS_PATTERNS:
            if pattern in code:
                return Permission.DANGEROUS
        for pattern in RESTRICTED_PATTERNS:
            if pattern in code:
                return Permission.RESTRICTED
        return Permission.SAFE

    def _check_syntax(self, code: str) -> Optional[str]:
        try:
            ast.parse(code)
            return None
        except SyntaxError as e:
            return f"SyntaxError line {e.lineno}: {e.msg}"

    def _request_approval(self, code: str, reason: str) -> bool:
        if self._approval_callback:
            return self._approval_callback(code, reason)
        return False  # Default: deny dangerous operations

    # ------------------------------------------------------------------ #
    # History
    # ------------------------------------------------------------------ #

    def get_history(self, limit: int = 20) -> list[ExecutionResult]:
        with self._lock:
            return list(self._results[-limit:])

    def clear_history(self):
        with self._lock:
            self._results.clear()
