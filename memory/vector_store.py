"""
PROJECT NEXUS — Vector Store
Lightweight embedding-based vector search using llama-cpp-python embedding model.
Falls back to keyword search when embedding model is unavailable.
"""
from __future__ import annotations
import json
import math
import numpy as np
from pathlib import Path
from typing import Optional


VECTOR_DB_PATH = Path("D:/PROJECT_NEXUS/memory/vectors.json")


class VectorStore:
    """
    Minimal vector store with cosine similarity search.

    Uses llama-cpp-python's embedding endpoint (nomic-embed-text)
    when available. Falls back to TF-IDF keyword matching otherwise.
    """

    def __init__(
        self,
        db_path: Optional[Path] = None,
        embed_model_path: Optional[str] = None,
    ):
        self.db_path = db_path or VECTOR_DB_PATH
        self.embed_model_path = embed_model_path
        self._store: dict[str, dict] = {}  # id -> {text, vector, metadata}
        self._embed_model = None
        self._load()
        if embed_model_path:
            self._init_embed_model()

    def _init_embed_model(self):
        try:
            from llama_cpp import Llama
            self._embed_model = Llama(
                model_path=self.embed_model_path,
                embedding=True,
                n_ctx=512,
                verbose=False,
            )
        except Exception:
            self._embed_model = None

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def add(self, entry_id: str, text: str, metadata: Optional[dict] = None) -> bool:
        """Add or update a text entry with its embedding."""
        vector = self._embed(text)
        self._store[entry_id] = {
            "text": text,
            "vector": vector,
            "metadata": metadata or {},
        }
        self._save()
        return True

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        """
        Find the top_k most similar entries to the query.
        Returns list of {id, text, score, metadata}.
        """
        if not self._store:
            return []

        q_vec = self._embed(query)
        scored = []
        for entry_id, item in self._store.items():
            score = self._cosine_sim(q_vec, item["vector"])
            scored.append({
                "id": entry_id,
                "text": item["text"],
                "score": round(score, 4),
                "metadata": item.get("metadata", {}),
            })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:top_k]

    def delete(self, entry_id: str) -> bool:
        if entry_id in self._store:
            del self._store[entry_id]
            self._save()
            return True
        return False

    def clear(self):
        self._store.clear()
        self._save()

    def count(self) -> int:
        return len(self._store)

    # ------------------------------------------------------------------ #
    # Embedding
    # ------------------------------------------------------------------ #

    def _embed(self, text: str) -> list[float]:
        if self._embed_model:
            try:
                result = self._embed_model.embed(text[:512])
                return result
            except Exception:
                pass
        # Fallback: simple TF-IDF-style bag-of-words vector
        return self._bow_vector(text)

    def _bow_vector(self, text: str, dim: int = 256) -> list[float]:
        """Deterministic character n-gram hashing into fixed-dim vector."""
        vec = [0.0] * dim
        words = text.lower().split()
        for w in words:
            # Hash word into bucket
            h = hash(w) % dim
            vec[h] += 1.0
        # L2 normalize
        norm = math.sqrt(sum(x*x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def _cosine_sim(self, a: list[float], b: list[float]) -> float:
        if len(a) != len(b):
            # Different dims (embedding vs fallback) — use keyword overlap
            return self._keyword_overlap(a, b)
        dot = sum(x*y for x, y in zip(a, b))
        na = math.sqrt(sum(x*x for x in a))
        nb = math.sqrt(sum(x*x for x in b))
        if na == 0 or nb == 0:
            return 0.0
        return dot / (na * nb)

    def _keyword_overlap(self, a: list[float], b: list[float]) -> float:
        # Fallback for dimension mismatch
        return 0.0

    # ------------------------------------------------------------------ #
    # Persistence
    # ------------------------------------------------------------------ #

    def _save(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump(self._store, f)

    def _load(self):
        if not self.db_path.exists():
            return
        try:
            with open(self.db_path, "r", encoding="utf-8") as f:
                self._store = json.load(f)
        except Exception:
            self._store = {}
