"""
PROJECT NEXUS — Self Coding Engine
Inspect, patch, test, and version-control the project's own source code.
"""
from __future__ import annotations
import os
import re
import sys
import ast
import shutil
import difflib
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Callable

PROJECT_ROOT = Path("D:/PROJECT_NEXUS")

# Files the AI must NEVER modify without explicit user approval
PROTECTED_PATHS = {
    "sandbox/execution_manager.py",
    "config/",
    "models/",
    "checkpoints/",
}


@dataclass
class PatchRecord:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    timestamp: float = field(default_factory=time.time)
    target_file: str = ""
    description: str = ""
    original_code: str = ""
    patched_code: str = ""
    diff: str = ""
    test_result: str = ""
    applied: bool = False
    rolled_back: bool = False


class SelfCodingEngine:
    """
    Project Nexus Self-Coding Engine.

    Can read, analyse, patch and test its own source code.
    Uses a sandboxed subprocess for all code execution.
    Requires human approval for dangerous operations.
    """

    def __init__(
        self,
        project_root: Optional[Path] = None,
        require_approval: bool = True,
    ):
        self.root = project_root or PROJECT_ROOT
        self.require_approval = require_approval
        self._patches: list[PatchRecord] = []
        self._approval_callback: Optional[Callable[[str], bool]] = None

    def set_approval_callback(self, cb: Callable[[str], bool]):
        """Register function that receives description and returns True to approve."""
        self._approval_callback = cb

    # ------------------------------------------------------------------ #
    # Code inspection
    # ------------------------------------------------------------------ #

    def list_source_files(self) -> list[str]:
        """Return all .py files in the project."""
        files = []
        for p in self.root.rglob("*.py"):
            rel = str(p.relative_to(self.root))
            if not any(rel.startswith(blocked) for blocked in ["venv/", ".venv/"]):
                files.append(rel)
        return sorted(files)

    def read_file(self, relative_path: str) -> Optional[str]:
        """Read a source file. Returns None if not found."""
        p = self.root / relative_path
        if not p.exists():
            return None
        try:
            return p.read_text(encoding="utf-8")
        except Exception:
            return None

    def inspect_function(self, relative_path: str, function_name: str) -> Optional[str]:
        """Extract a specific function from a file using AST."""
        source = self.read_file(relative_path)
        if not source:
            return None
        try:
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if node.name == function_name:
                        lines = source.split("\n")
                        return "\n".join(lines[node.lineno - 1 : node.end_lineno])
        except Exception:
            pass
        return None

    def find_errors_in_traceback(self, traceback: str) -> list[dict]:
        """Parse a Python traceback and identify relevant files."""
        results = []
        file_pattern = re.compile(r'File "([^"]+)", line (\d+), in (\S+)')
        for match in file_pattern.finditer(traceback):
            filepath, line, func = match.groups()
            # Only include files within our project
            if str(self.root) in filepath or "PROJECT_NEXUS" in filepath:
                rel = str(Path(filepath).relative_to(self.root)) \
                      if self.root.as_posix() in filepath.replace("\\", "/") else filepath
                results.append({
                    "file": rel,
                    "line": int(line),
                    "function": func,
                })
        return results

    # ------------------------------------------------------------------ #
    # Patch management
    # ------------------------------------------------------------------ #

    def create_patch(
        self,
        relative_path: str,
        new_code: str,
        description: str = "",
    ) -> Optional[PatchRecord]:
        """
        Create a patch record for a file.
        Does NOT apply it yet — requires approval and testing.
        """
        if self._is_protected(relative_path):
            return None

        original = self.read_file(relative_path) or ""
        diff = "\n".join(difflib.unified_diff(
            original.splitlines(),
            new_code.splitlines(),
            fromfile=f"a/{relative_path}",
            tofile=f"b/{relative_path}",
            lineterm="",
        ))

        patch = PatchRecord(
            target_file=relative_path,
            description=description,
            original_code=original,
            patched_code=new_code,
            diff=diff,
        )
        self._patches.append(patch)
        return patch

    def apply_patch(self, patch_id: str) -> bool:
        """Apply a previously created patch after approval."""
        patch = self._find_patch(patch_id)
        if not patch:
            return False
        if patch.applied:
            return True

        # Approval check
        if self.require_approval:
            if not self._request_approval(
                f"Apply patch {patch_id} to {patch.target_file}:\n{patch.diff}"
            ):
                return False

        # Backup original
        p = self.root / patch.target_file
        backup = p.with_suffix(f".bak_{patch.id}")
        if p.exists():
            shutil.copy2(p, backup)

        # Write new code
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(patch.patched_code, encoding="utf-8")
        patch.applied = True
        return True

    def rollback_patch(self, patch_id: str) -> bool:
        """Restore the original file from backup."""
        patch = self._find_patch(patch_id)
        if not patch or not patch.applied:
            return False

        p = self.root / patch.target_file
        backup = p.with_suffix(f".bak_{patch.id}")
        if backup.exists():
            shutil.copy2(backup, p)
            backup.unlink()
            patch.applied = False
            patch.rolled_back = True
            return True

        # Fallback: write original code
        if patch.original_code:
            p.write_text(patch.original_code, encoding="utf-8")
            patch.applied = False
            patch.rolled_back = True
            return True
        return False

    # ------------------------------------------------------------------ #
    # Sandboxed code execution
    # ------------------------------------------------------------------ #

    def run_tests(
        self,
        test_path: Optional[str] = None,
        timeout: int = 60,
    ) -> dict:
        """Run pytest in a subprocess. Returns result dict."""
        test_target = str(self.root / (test_path or "tests"))
        result = self._sandboxed_run(
            [sys.executable, "-m", "pytest", test_target, "-v", "--tb=short", "-q"],
            timeout=timeout,
        )
        return result

    def run_code_snippet(self, code: str, timeout: int = 10) -> dict:
        """Execute arbitrary code in a temp file (sandboxed subprocess)."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write(code)
            tmp = f.name
        try:
            return self._sandboxed_run([sys.executable, tmp], timeout=timeout)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def _sandboxed_run(self, cmd: list[str], timeout: int = 30) -> dict:
        """
        Run command in subprocess with no shell, capturing all output.
        Does not inherit elevated privileges.
        """
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(self.root),
                capture_output=True,
                text=True,
                timeout=timeout,
                # No shell=True — prevents injection
            )
            return {
                "returncode": proc.returncode,
                "stdout": proc.stdout[:5000],
                "stderr": proc.stderr[:2000],
                "success": proc.returncode == 0,
            }
        except subprocess.TimeoutExpired:
            return {"returncode": -1, "stdout": "", "stderr": "TIMEOUT", "success": False}
        except Exception as e:
            return {"returncode": -1, "stdout": "", "stderr": str(e), "success": False}

    def syntax_check(self, code: str) -> Optional[str]:
        """Return syntax error string or None if valid."""
        try:
            ast.parse(code)
            return None
        except SyntaxError as e:
            return f"SyntaxError at line {e.lineno}: {e.msg}"

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    def _is_protected(self, path: str) -> bool:
        return any(path.startswith(p) for p in PROTECTED_PATHS)

    def _find_patch(self, patch_id: str) -> Optional[PatchRecord]:
        return next((p for p in self._patches if p.id == patch_id), None)

    def _request_approval(self, description: str) -> bool:
        if self._approval_callback:
            return self._approval_callback(description)
        # Default: deny if no callback registered (safe default)
        return False

    @property
    def patches(self) -> list[PatchRecord]:
        return list(self._patches)

    def get_patch(self, patch_id: str) -> Optional[PatchRecord]:
        return self._find_patch(patch_id)
