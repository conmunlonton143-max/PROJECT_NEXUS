"""
PROJECT NEXUS — Model Manager
Handles model discovery, download, verification, and switching.
"""
from __future__ import annotations
import os
import json
import hashlib
import threading
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional, Callable

MODELS_DIR = Path("D:/PROJECT_NEXUS/models")
REGISTRY_FILE = MODELS_DIR / "registry.json"

# Curated model catalog — only models compatible with 8GB VRAM
MODEL_CATALOG: list[dict] = [
    {
        "id": "qwen2.5-7b-instruct-q4_k_m",
        "name": "Qwen2.5-7B-Instruct (Q4_K_M)",
        "repo": "bartowski/Qwen2.5-7B-Instruct-GGUF",
        "filename": "Qwen2.5-7B-Instruct-Q4_K_M.gguf",
        "size_gb": 4.68,
        "vram_gb": 6.0,
        "type": "chat+coding",
        "context": 32768,
        "license": "Apache 2.0",
        "recommended": True,
        "description": "Best all-rounder for 8GB VRAM. Strong coding and reasoning.",
    },
    {
        "id": "qwen2.5-7b-instruct-q5_k_m",
        "name": "Qwen2.5-7B-Instruct (Q5_K_M)",
        "repo": "Qwen/Qwen2.5-7B-Instruct-GGUF",
        "filename": "qwen2.5-7b-instruct-q5_k_m.gguf",
        "size_gb": 5.33,
        "vram_gb": 6.8,
        "type": "chat+coding",
        "context": 32768,
        "license": "Apache 2.0",
        "recommended": False,
        "description": "Higher quality than Q4, still fits 8GB with care.",
    },
    {
        "id": "qwen2.5-coder-7b-q4_k_m",
        "name": "Qwen2.5-Coder-7B-Instruct (Q4_K_M)",
        "repo": "Qwen/Qwen2.5-Coder-7B-Instruct-GGUF",
        "filename": "qwen2.5-coder-7b-instruct-q4_k_m.gguf",
        "size_gb": 4.68,
        "vram_gb": 6.0,
        "type": "coding",
        "context": 32768,
        "license": "Apache 2.0",
        "recommended": False,
        "description": "Specialized for Python/code tasks. Best HumanEval in 7B class.",
    },
    {
        "id": "deepseek-r1-distill-qwen-7b-q4",
        "name": "DeepSeek-R1-Distill-Qwen-7B (Q4_K_M)",
        "repo": "bartowski/DeepSeek-R1-Distill-Qwen-7B-GGUF",
        "filename": "DeepSeek-R1-Distill-Qwen-7B-Q4_K_M.gguf",
        "size_gb": 4.70,
        "vram_gb": 6.0,
        "type": "reasoning",
        "context": 32768,
        "license": "MIT",
        "recommended": False,
        "description": "Chain-of-thought reasoning distilled from DeepSeek-R1.",
    },
    {
        "id": "nomic-embed-text-v1.5",
        "name": "nomic-embed-text-v1.5 (F16)",
        "repo": "nomic-ai/nomic-embed-text-v1.5-GGUF",
        "filename": "nomic-embed-text-v1.5.f16.gguf",
        "size_gb": 0.27,
        "vram_gb": 0.5,
        "type": "embedding",
        "context": 8192,
        "license": "Apache 2.0",
        "recommended": True,
        "description": "Lightweight embedding model for memory vector search.",
    },
]


@dataclass
class InstalledModel:
    id: str
    name: str
    path: str
    size_gb: float
    type: str
    verified: bool = False
    md5: str = ""
    installed_at: str = ""


class ModelManager:
    """Manages model catalog, download, verification and switching."""

    def __init__(self, models_dir: Optional[Path] = None):
        self.models_dir = models_dir or MODELS_DIR
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self._installed: dict[str, InstalledModel] = {}
        self._download_lock = threading.Lock()
        self._load_registry()

    # ------------------------------------------------------------------ #
    # Catalog
    # ------------------------------------------------------------------ #

    def catalog(self) -> list[dict]:
        return MODEL_CATALOG

    def get_catalog_entry(self, model_id: str) -> Optional[dict]:
        for m in MODEL_CATALOG:
            if m["id"] == model_id:
                return m
        return None

    # ------------------------------------------------------------------ #
    # Installed models
    # ------------------------------------------------------------------ #

    def installed_models(self) -> list[InstalledModel]:
        return list(self._installed.values())

    def is_installed(self, model_id: str) -> bool:
        return model_id in self._installed

    def get_model_path(self, model_id: str) -> Optional[str]:
        m = self._installed.get(model_id)
        return m.path if m else None

    def find_installed_gguf(self) -> list[str]:
        """Scan models dir for any .gguf files, even outside registry."""
        return [str(p) for p in self.models_dir.glob("**/*.gguf")]

    # ------------------------------------------------------------------ #
    # Download
    # ------------------------------------------------------------------ #

    def download_model(
        self,
        model_id: str,
        progress_callback: Optional[Callable[[str, float], None]] = None,
    ) -> bool:
        """
        Download a model from HuggingFace Hub.

        progress_callback(status_msg, progress_0_to_1)
        """
        entry = self.get_catalog_entry(model_id)
        if not entry:
            if progress_callback:
                progress_callback(f"Unknown model id: {model_id}", 0)
            return False

        dest = self.models_dir / entry["filename"]
        if dest.exists():
            if progress_callback:
                progress_callback("Already downloaded.", 1.0)
            self._register_model(model_id, entry, str(dest))
            return True

        def _prog(msg, pct):
            if progress_callback:
                progress_callback(msg, pct)

        try:
            from huggingface_hub import hf_hub_download
            _prog(f"Downloading {entry['name']} ({entry['size_gb']:.1f} GB)...", 0.0)

            path = hf_hub_download(
                repo_id=entry["repo"],
                filename=entry["filename"],
                local_dir=str(self.models_dir),
                local_dir_use_symlinks=False,
            )
            _prog("Download complete. Verifying...", 0.95)
            self._register_model(model_id, entry, str(path))
            _prog("Model ready.", 1.0)
            return True

        except Exception as e:
            _prog(f"Download failed: {e}", 0)
            return False

    # ------------------------------------------------------------------ #
    # Verification
    # ------------------------------------------------------------------ #

    def verify_model(self, model_id: str) -> bool:
        """Verify model file exists and is non-empty."""
        m = self._installed.get(model_id)
        if not m:
            return False
        p = Path(m.path)
        if not p.exists():
            return False
        if p.stat().st_size < 1_000_000:  # < 1MB = corrupt
            return False
        m.verified = True
        self._save_registry()
        return True

    def delete_model(self, model_id: str) -> bool:
        """Delete model file and remove from registry."""
        m = self._installed.get(model_id)
        if not m:
            return False
        p = Path(m.path)
        if p.exists():
            p.unlink()
        del self._installed[model_id]
        self._save_registry()
        return True

    # ------------------------------------------------------------------ #
    # Registry persistence
    # ------------------------------------------------------------------ #

    def _register_model(self, model_id: str, entry: dict, path: str):
        import datetime
        self._installed[model_id] = InstalledModel(
            id=model_id,
            name=entry["name"],
            path=path,
            size_gb=entry["size_gb"],
            type=entry["type"],
            verified=Path(path).exists(),
            installed_at=datetime.datetime.now().isoformat(),
        )
        self._save_registry()

    def _save_registry(self):
        data = {mid: asdict(m) for mid, m in self._installed.items()}
        with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def _load_registry(self):
        if not REGISTRY_FILE.exists():
            # Auto-detect any .gguf files already in models dir
            self._auto_detect()
            return
        try:
            with open(REGISTRY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            for mid, raw in data.items():
                self._installed[mid] = InstalledModel(**raw)
        except Exception:
            self._auto_detect()

    def _auto_detect(self):
        """Register any GGUF files found in models dir."""
        for p in self.models_dir.glob("*.gguf"):
            # Try to match against catalog
            matched = False
            for entry in MODEL_CATALOG:
                if entry["filename"] == p.name:
                    self._register_model(entry["id"], entry, str(p))
                    matched = True
                    break
            if not matched:
                # Register as unknown
                self._installed[p.stem] = InstalledModel(
                    id=p.stem,
                    name=p.name,
                    path=str(p),
                    size_gb=round(p.stat().st_size / 1024**3, 2),
                    type="unknown",
                    verified=True,
                )
