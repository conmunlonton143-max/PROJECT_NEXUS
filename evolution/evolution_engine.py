"""
PROJECT NEXUS — Evolution Engine
Orchestrates the OBSERVE → DIAGNOSE → PROPOSE → EXPERIMENT → EVALUATE → ACCEPT/REJECT loop.
"""
from __future__ import annotations
import uuid
import time
import json
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Optional


class EvolutionStage(str, Enum):
    OBSERVE = "observe"
    DIAGNOSE = "diagnose"
    PROPOSE = "propose"
    EXPERIMENT = "experiment"
    EVALUATE = "evaluate"
    ACCEPT = "accept"
    REJECT = "reject"
    IDLE = "idle"


class ImprovementType(str, Enum):
    PROMPT_OPTIMIZATION = "prompt_optimization"
    MEMORY_IMPROVEMENT = "memory_improvement"
    RETRIEVAL_IMPROVEMENT = "retrieval_improvement"
    LORA_TRAINING = "lora_training"
    WEIGHT_MODIFICATION = "weight_modification"


@dataclass
class Experiment:
    id: str = field(default_factory=lambda: f"EXP-{str(uuid.uuid4())[:6].upper()}")
    created_at: float = field(default_factory=time.time)
    base_model: str = ""
    improvement_type: str = ImprovementType.PROMPT_OPTIMIZATION
    description: str = ""
    hypothesis: str = ""
    modified_parameters: dict = field(default_factory=dict)
    benchmark_before: dict = field(default_factory=dict)
    benchmark_after: dict = field(default_factory=dict)
    resource_usage: dict = field(default_factory=dict)
    status: str = EvolutionStage.IDLE
    accepted: bool = False
    rejection_reason: str = ""
    notes: str = ""
    checkpoint_path: str = ""
    duration_sec: float = 0.0


class EvolutionEngine:
    """
    Controls the self-improvement loop for Project Nexus.

    Strictly separates the five improvement mechanisms:
    1. Prompt optimization (no model change)
    2. Memory improvement (no model change)
    3. Retrieval improvement (no model change)
    4. LoRA adapter training (adapter change, base intact)
    5. Direct weight modification (copy, never overwrites original)
    """

    EXPERIMENTS_PATH = Path("D:/PROJECT_NEXUS/experiments")
    REGISTRY_PATH = Path("D:/PROJECT_NEXUS/experiments/registry.json")

    def __init__(self):
        self.EXPERIMENTS_PATH.mkdir(parents=True, exist_ok=True)
        self._experiments: list[Experiment] = []
        self._current_stage = EvolutionStage.IDLE
        self._active_experiment: Optional[Experiment] = None
        self._load_registry()

    # ------------------------------------------------------------------ #
    # Stage machine
    # ------------------------------------------------------------------ #

    @property
    def current_stage(self) -> str:
        return self._current_stage

    @property
    def active_experiment(self) -> Optional[Experiment]:
        return self._active_experiment

    def observe(self, diagnosis_records: list[dict]) -> dict:
        """OBSERVE: Analyse error records to identify improvement opportunity."""
        self._current_stage = EvolutionStage.OBSERVE

        if not diagnosis_records:
            return {"opportunity": None, "reason": "No errors to analyse"}

        # Count error categories
        category_counts: dict[str, int] = {}
        for r in diagnosis_records:
            cat = r.get("error_category", "unknown")
            category_counts[cat] = category_counts.get(cat, 0) + 1

        dominant = max(category_counts, key=category_counts.get) if category_counts else None
        count = category_counts.get(dominant, 0) if dominant else 0

        opportunity = None
        if dominant == "python_error" and count >= 2:
            opportunity = ImprovementType.PROMPT_OPTIMIZATION
        elif dominant == "reasoning" and count >= 3:
            opportunity = ImprovementType.LORA_TRAINING
        elif dominant == "context_retrieval":
            opportunity = ImprovementType.RETRIEVAL_IMPROVEMENT

        return {
            "opportunity": opportunity,
            "dominant_error": dominant,
            "error_counts": category_counts,
        }

    def diagnose(self, observation: dict) -> dict:
        """DIAGNOSE: Determine what exactly needs improvement."""
        self._current_stage = EvolutionStage.DIAGNOSE
        opp = observation.get("opportunity")
        if not opp:
            return {"viable": False, "reason": "No clear improvement target"}

        return {
            "viable": True,
            "improvement_type": opp,
            "target": observation.get("dominant_error"),
            "approach": self._get_approach(opp),
        }

    def propose(self, diagnosis: dict) -> Optional[Experiment]:
        """PROPOSE: Create an experiment proposal."""
        self._current_stage = EvolutionStage.PROPOSE
        if not diagnosis.get("viable"):
            return None

        exp = Experiment(
            base_model="Qwen2.5-7B-Instruct-Q4_K_M",
            improvement_type=diagnosis["improvement_type"],
            description=f"Address {diagnosis['target']} errors via {diagnosis['improvement_type']}",
            hypothesis=f"Improving {diagnosis['improvement_type']} will reduce {diagnosis['target']} errors",
            status=EvolutionStage.PROPOSE,
        )
        self._active_experiment = exp
        self._experiments.append(exp)
        self._save_registry()
        return exp

    def start_experiment(self, experiment_id: str) -> bool:
        """EXPERIMENT: Begin running the experiment."""
        exp = self._find_experiment(experiment_id)
        if not exp:
            return False
        self._current_stage = EvolutionStage.EXPERIMENT
        exp.status = EvolutionStage.EXPERIMENT
        exp.created_at = time.time()
        self._save_registry()
        return True

    def record_benchmark(self, experiment_id: str, phase: str, results: dict):
        """Record benchmark results (before or after)."""
        exp = self._find_experiment(experiment_id)
        if not exp:
            return
        if phase == "before":
            exp.benchmark_before = results
        else:
            exp.benchmark_after = results
        self._save_registry()

    def evaluate(self, experiment_id: str) -> dict:
        """EVALUATE: Compare before/after and determine if improvement is real."""
        self._current_stage = EvolutionStage.EVALUATE
        exp = self._find_experiment(experiment_id)
        if not exp:
            return {"decision": "reject", "reason": "Experiment not found"}

        exp.status = EvolutionStage.EVALUATE

        before = exp.benchmark_before
        after = exp.benchmark_after

        if not before or not after:
            return {"decision": "reject", "reason": "Missing benchmark data"}

        # Check for improvement without regression
        improvements = []
        regressions = []

        for metric, before_val in before.items():
            after_val = after.get(metric, before_val)
            if isinstance(before_val, (int, float)) and isinstance(after_val, (int, float)):
                delta = after_val - before_val
                if delta > 0.02:  # >2% improvement
                    improvements.append(metric)
                elif delta < -0.05:  # >5% regression
                    regressions.append(metric)

        if regressions:
            return {
                "decision": "reject",
                "reason": f"Regressions detected in: {regressions}",
                "improvements": improvements,
                "regressions": regressions,
            }

        if not improvements:
            return {
                "decision": "reject",
                "reason": "No measurable improvement detected",
            }

        return {
            "decision": "accept",
            "improvements": improvements,
            "regressions": [],
        }

    def accept(self, experiment_id: str):
        self._current_stage = EvolutionStage.ACCEPT
        exp = self._find_experiment(experiment_id)
        if exp:
            exp.accepted = True
            exp.status = EvolutionStage.ACCEPT
            exp.duration_sec = time.time() - exp.created_at
            self._save_registry()

    def reject(self, experiment_id: str, reason: str = ""):
        self._current_stage = EvolutionStage.REJECT
        exp = self._find_experiment(experiment_id)
        if exp:
            exp.accepted = False
            exp.status = EvolutionStage.REJECT
            exp.rejection_reason = reason
            exp.duration_sec = time.time() - exp.created_at
            self._save_registry()

    def reset_to_idle(self):
        self._current_stage = EvolutionStage.IDLE
        self._active_experiment = None

    # ------------------------------------------------------------------ #
    # Stats
    # ------------------------------------------------------------------ #

    def get_stats(self) -> dict:
        total = len(self._experiments)
        accepted = sum(1 for e in self._experiments if e.accepted)
        rejected = sum(1 for e in self._experiments if e.status == EvolutionStage.REJECT)
        return {
            "total_experiments": total,
            "accepted": accepted,
            "rejected": rejected,
            "pending": total - accepted - rejected,
            "current_stage": self._current_stage,
        }

    def get_history(self, limit: int = 20) -> list[dict]:
        return [asdict(e) for e in self._experiments[-limit:]]

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    def _get_approach(self, improvement_type: str) -> str:
        approaches = {
            ImprovementType.PROMPT_OPTIMIZATION: "Refine system prompt and few-shot examples",
            ImprovementType.MEMORY_IMPROVEMENT: "Expand long-term memory and improve retrieval",
            ImprovementType.RETRIEVAL_IMPROVEMENT: "Improve vector search and context selection",
            ImprovementType.LORA_TRAINING: "Train LoRA adapter on corrected examples",
            ImprovementType.WEIGHT_MODIFICATION: "Direct tensor weight adjustment (experimental)",
        }
        return approaches.get(improvement_type, "Unknown approach")

    def _find_experiment(self, exp_id: str) -> Optional[Experiment]:
        return next((e for e in self._experiments if e.id == exp_id), None)

    def _save_registry(self):
        with open(self.REGISTRY_PATH, "w", encoding="utf-8") as f:
            json.dump([asdict(e) for e in self._experiments], f, indent=2)

    def _load_registry(self):
        if not self.REGISTRY_PATH.exists():
            return
        try:
            with open(self.REGISTRY_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._experiments = [Experiment(**d) for d in data]
        except Exception:
            self._experiments = []
