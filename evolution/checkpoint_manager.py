"""
PROJECT NEXUS — Experiment Tracker & Checkpoint Manager
Tracks all experiments and manages model checkpoints.
"""
from __future__ import annotations
import json
import time
import shutil
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional


CHECKPOINT_DIR = Path("D:/PROJECT_NEXUS/checkpoints")
TRACKER_DB = Path("D:/PROJECT_NEXUS/experiments/tracker.json")


@dataclass
class Checkpoint:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    model_type: str = ""       # "base" | "lora" | "weight_modified"
    source_experiment: str = ""
    path: str = ""
    benchmark_score: float = 0.0
    benchmark_details: dict = field(default_factory=dict)
    size_gb: float = 0.0
    created_at: float = field(default_factory=time.time)
    is_best: bool = False
    notes: str = ""


class ExperimentTracker:
    """Tracks experiment history and manages checkpoint lifecycle."""

    def __init__(self):
        CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
        TRACKER_DB.parent.mkdir(parents=True, exist_ok=True)
        self._checkpoints: list[Checkpoint] = []
        self._load()

    def register_checkpoint(
        self,
        name: str,
        path: str,
        model_type: str = "base",
        experiment_id: str = "",
        benchmark_score: float = 0.0,
        benchmark_details: Optional[dict] = None,
        notes: str = "",
    ) -> Checkpoint:
        cp = Checkpoint(
            name=name,
            model_type=model_type,
            source_experiment=experiment_id,
            path=path,
            benchmark_score=benchmark_score,
            benchmark_details=benchmark_details or {},
            notes=notes,
        )
        if Path(path).exists():
            cp.size_gb = round(Path(path).stat().st_size / 1024**3, 3)
        self._checkpoints.append(cp)
        self._update_best()
        self._save()
        return cp

    def get_best_checkpoint(self) -> Optional[Checkpoint]:
        """Return checkpoint with highest benchmark score."""
        valid = [c for c in self._checkpoints if c.benchmark_score > 0]
        if not valid:
            return None
        return max(valid, key=lambda c: c.benchmark_score)

    def compare(self, cp_id_a: str, cp_id_b: str) -> dict:
        """Compare two checkpoints by their benchmark scores."""
        a = self._find(cp_id_a)
        b = self._find(cp_id_b)
        if not a or not b:
            return {"error": "Checkpoint not found"}
        delta = a.benchmark_score - b.benchmark_score
        return {
            "checkpoint_a": {"id": a.id, "name": a.name, "score": a.benchmark_score},
            "checkpoint_b": {"id": b.id, "name": b.name, "score": b.benchmark_score},
            "delta": round(delta, 4),
            "winner": a.id if delta > 0 else (b.id if delta < 0 else "tie"),
        }

    def rollback_to(self, checkpoint_id: str, target_path: str) -> bool:
        """Copy a checkpoint back to a target path (rollback)."""
        cp = self._find(checkpoint_id)
        if not cp or not Path(cp.path).exists():
            return False
        try:
            shutil.copy2(cp.path, target_path)
            return True
        except Exception:
            return False

    def delete_checkpoint(self, checkpoint_id: str, delete_file: bool = False) -> bool:
        cp = self._find(checkpoint_id)
        if not cp:
            return False
        if delete_file and Path(cp.path).exists():
            try:
                if Path(cp.path).is_dir():
                    shutil.rmtree(cp.path)
                else:
                    Path(cp.path).unlink()
            except Exception:
                pass
        self._checkpoints = [c for c in self._checkpoints if c.id != checkpoint_id]
        self._save()
        return True

    def list_checkpoints(self) -> list[dict]:
        return [asdict(c) for c in sorted(
            self._checkpoints, key=lambda c: c.created_at, reverse=True
        )]

    def _update_best(self):
        best = self.get_best_checkpoint()
        for cp in self._checkpoints:
            cp.is_best = (best is not None and cp.id == best.id)

    def _find(self, cp_id: str) -> Optional[Checkpoint]:
        return next((c for c in self._checkpoints if c.id == cp_id), None)

    def _save(self):
        with open(TRACKER_DB, "w", encoding="utf-8") as f:
            json.dump([asdict(c) for c in self._checkpoints], f, indent=2)

    def _load(self):
        if not TRACKER_DB.exists():
            return
        try:
            with open(TRACKER_DB, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._checkpoints = [Checkpoint(**d) for d in data]
        except Exception:
            self._checkpoints = []
