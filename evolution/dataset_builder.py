"""
PROJECT NEXUS — Dataset Builder for LoRA Self-Evolution (Phase 3)
Builds strict Train / Val / Test splits from diagnosed errors and coding tasks
to prevent data leakage during LoRA fine-tuning.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Optional


DATASET_DIR = Path("D:/PROJECT_NEXUS/experiments/datasets")


class EvolutionDatasetBuilder:
    """Builds non-overlapping train/val/test JSONL datasets for LoRA training."""

    def __init__(self, output_dir: Optional[Path] = None):
        self.output_dir = output_dir or DATASET_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def build_from_records(self, error_records: list[dict]) -> dict:
        """Convert error/correction records into train/val/test splits."""
        samples = []
        for rec in error_records:
            task = rec.get("task", "").strip()
            proposal = rec.get("correction_proposal", "").strip()
            corrected = rec.get("corrected_response", "").strip()
            target = corrected or proposal
            if task and target:
                samples.append({"input": task, "output": target})

        # Add built-in coding & reasoning seed examples if small
        if len(samples) < 6:
            samples.extend([
                {"input": "Write a Python function to check if a number is prime.",
                 "output": "def is_prime(n: int) -> bool:\n    if n < 2: return False\n    return all(n % i != 0 for i in range(2, int(n**0.5) + 1))"},
                {"input": "Fix: def greet(name) print('Hi', name)",
                 "output": "def greet(name: str) -> None:\n    print('Hi', name)"},
                {"input": "Compute 12 * 15.", "output": "180"},
            ])

        n = len(samples)
        t_end = max(1, int(n * 0.7))
        v_end = max(t_end + 1, int(n * 0.85)) if n >= 3 else n

        splits = {
            "train": samples[:t_end],
            "val": samples[t_end:v_end],
            "test": samples[v_end:],
        }

        paths = {}
        for split_name, items in splits.items():
            p = self.output_dir / f"evolution_{split_name}.jsonl"
            with open(p, "w", encoding="utf-8") as f:
                for item in items:
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")
            paths[split_name] = str(p)

        return {"counts": {k: len(v) for k, v in splits.items()}, "paths": paths}
