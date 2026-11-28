"""
PROJECT NEXUS — Patch Manager (Sandbox)
Manages code patches with diff preview, apply, and rollback.
"""
from __future__ import annotations
import difflib
import json
import shutil
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path("D:/PROJECT_NEXUS")
PATCH_STORE = PROJECT_ROOT / "logs" / "patches.json"
BACKUP_DIR = PROJECT_ROOT / "logs" / "backups"


@dataclass
class Patch:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    target: str = ""       # Relative path from PROJECT_ROOT
    description: str = ""
    original: str = ""
    patched: str = ""
    diff: str = ""
    created_at: float = field(default_factory=time.time)
    applied: bool = False
    rolled_back: bool = False
    test_result: str = ""


class PatchManager:
    """
    Manages code patches for the self-coding engine.
    Every patch is stored, diffed, and reversible.
    """

    def __init__(self):
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        PATCH_STORE.parent.mkdir(parents=True, exist_ok=True)
        self._patches: list[Patch] = []
        self._load()

    def create(self, target: str, new_content: str, description: str = "") -> Patch:
        """Create a patch from current file content to new_content."""
        full_path = PROJECT_ROOT / target
        original = full_path.read_text(encoding="utf-8") if full_path.exists() else ""
        diff = "".join(difflib.unified_diff(
            original.splitlines(keepends=True),
            new_content.splitlines(keepends=True),
            fromfile=f"a/{target}",
            tofile=f"b/{target}",
        ))
        patch = Patch(
            target=target,
            description=description,
            original=original,
            patched=new_content,
            diff=diff,
        )
        self._patches.append(patch)
        self._save()
        return patch

    def apply(self, patch_id: str) -> bool:
        patch = self._get(patch_id)
        if not patch or patch.applied:
            return False
        full_path = PROJECT_ROOT / patch.target
        # Backup
        backup = BACKUP_DIR / f"{patch_id}_{full_path.name}"
        if full_path.exists():
            shutil.copy2(full_path, backup)
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(patch.patched, encoding="utf-8")
        patch.applied = True
        self._save()
        return True

    def rollback(self, patch_id: str) -> bool:
        patch = self._get(patch_id)
        if not patch or not patch.applied:
            return False
        full_path = PROJECT_ROOT / patch.target
        backup = BACKUP_DIR / f"{patch_id}_{full_path.name}"
        if backup.exists():
            shutil.copy2(backup, full_path)
        elif patch.original:
            full_path.write_text(patch.original, encoding="utf-8")
        else:
            return False
        patch.applied = False
        patch.rolled_back = True
        self._save()
        return True

    def set_test_result(self, patch_id: str, result: str):
        patch = self._get(patch_id)
        if patch:
            patch.test_result = result
            self._save()

    def list_patches(self) -> list[dict]:
        return [asdict(p) for p in reversed(self._patches)]

    def get_diff(self, patch_id: str) -> str:
        patch = self._get(patch_id)
        return patch.diff if patch else ""

    def _get(self, patch_id: str) -> Optional[Patch]:
        return next((p for p in self._patches if p.id == patch_id), None)

    def _save(self):
        with open(PATCH_STORE, "w", encoding="utf-8") as f:
            json.dump([asdict(p) for p in self._patches[-200:]], f, indent=2)

    def _load(self):
        if not PATCH_STORE.exists():
            return
        try:
            with open(PATCH_STORE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._patches = [Patch(**d) for d in data]
        except Exception:
            self._patches = []
