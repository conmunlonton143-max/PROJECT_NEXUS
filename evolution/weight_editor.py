"""
PROJECT NEXUS — Weight Editor
Phase B: Controlled direct tensor weight inspection and modification.
NEVER overwrites original model. Always works on copies.
"""
from __future__ import annotations
import os
import json
import shutil
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional


WEIGHT_LAB_DIR = Path("D:/PROJECT_NEXUS/experiments/weight_lab")


@dataclass
class TensorInfo:
    name: str
    shape: list[int]
    dtype: str
    num_elements: int
    size_mb: float
    mean: float = 0.0
    std: float = 0.0
    min_val: float = 0.0
    max_val: float = 0.0


@dataclass
class WeightModification:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    tensor_name: str = ""
    operation: str = ""   # "scale" | "noise" | "zero" | "custom"
    parameters: dict = field(default_factory=dict)
    description: str = ""
    created_at: float = field(default_factory=time.time)
    applied: bool = False
    reverted: bool = False


class WeightEditor:
    """
    Direct tensor weight inspection and controlled modification.

    Safety rules:
    1. NEVER modifies original model files
    2. All changes go to a dated copy in experiments/weight_lab/
    3. Each modification is logged with full audit trail
    4. Reverts are always possible from the unmodified copy
    5. Only safetensors format supported (safe serialization)
    """

    def __init__(self):
        WEIGHT_LAB_DIR.mkdir(parents=True, exist_ok=True)
        self._model_tensors: dict[str, any] = {}   # name -> tensor
        self._source_path: Optional[str] = None
        self._working_copy_path: Optional[str] = None
        self._modifications: list[WeightModification] = []

    # ------------------------------------------------------------------ #
    # Model inspection (read-only)
    # ------------------------------------------------------------------ #

    def load_for_inspection(self, model_path: str) -> list[TensorInfo]:
        """
        Load model weights READ-ONLY for inspection.
        Does NOT create a working copy.
        """
        try:
            from safetensors import safe_open
            tensors_info = []
            with safe_open(model_path, framework="pt", device="cpu") as f:
                for key in f.keys():
                    t = f.get_tensor(key)
                    info = TensorInfo(
                        name=key,
                        shape=list(t.shape),
                        dtype=str(t.dtype),
                        num_elements=t.numel(),
                        size_mb=round(t.numel() * t.element_size() / 1024**2, 3),
                        mean=float(t.float().mean()),
                        std=float(t.float().std()),
                        min_val=float(t.float().min()),
                        max_val=float(t.float().max()),
                    )
                    tensors_info.append(info)
            return tensors_info
        except ImportError:
            return []
        except Exception as e:
            print(f"WeightEditor: load error: {e}")
            return []

    def inspect_tensor(self, model_path: str, tensor_name: str) -> Optional[TensorInfo]:
        """Get detailed stats for a specific tensor."""
        all_tensors = self.load_for_inspection(model_path)
        return next((t for t in all_tensors if t.name == tensor_name), None)

    # ------------------------------------------------------------------ #
    # Working copy management
    # ------------------------------------------------------------------ #

    def create_working_copy(self, source_model_path: str) -> Optional[str]:
        """
        Create a dated copy of the model for experimentation.
        Original is never touched.
        """
        source = Path(source_model_path)
        if not source.exists():
            return None

        exp_id = str(uuid.uuid4())[:6].upper()
        copy_dir = WEIGHT_LAB_DIR / f"exp_{exp_id}"
        copy_dir.mkdir(parents=True, exist_ok=True)
        dest = copy_dir / source.name

        shutil.copy2(source, dest)
        self._source_path = source_model_path
        self._working_copy_path = str(dest)

        # Save experiment metadata
        meta = {
            "exp_id": exp_id,
            "source": source_model_path,
            "copy": str(dest),
            "created_at": time.time(),
        }
        with open(copy_dir / "meta.json", "w") as f:
            json.dump(meta, f, indent=2)

        return str(dest)

    # ------------------------------------------------------------------ #
    # Modifications (on working copy only)
    # ------------------------------------------------------------------ #

    def propose_modification(
        self,
        tensor_name: str,
        operation: str,
        parameters: dict,
        description: str = "",
    ) -> WeightModification:
        """
        Register a proposed weight modification.
        Does NOT apply it — requires explicit apply_modification() call.
        """
        mod = WeightModification(
            tensor_name=tensor_name,
            operation=operation,
            parameters=parameters,
            description=description,
        )
        self._modifications.append(mod)
        return mod

    def apply_modification(self, mod_id: str) -> bool:
        """Apply a proposed modification to the WORKING COPY only."""
        if not self._working_copy_path:
            return False

        mod = next((m for m in self._modifications if m.id == mod_id), None)
        if not mod or mod.applied:
            return False

        try:
            import torch
            from safetensors import safe_open
            from safetensors.torch import save_file

            with safe_open(self._working_copy_path, framework="pt", device="cpu") as f:
                tensors = {k: f.get_tensor(k).clone() for k in f.keys()}
            if mod.tensor_name not in tensors:
                return False

            t = tensors[mod.tensor_name].float()

            if mod.operation == "scale":
                factor = mod.parameters.get("factor", 1.0)
                tensors[mod.tensor_name] = (t * factor).to(tensors[mod.tensor_name].dtype)
            elif mod.operation == "noise":
                scale = mod.parameters.get("scale", 0.001)
                noise = torch.randn_like(t) * scale
                tensors[mod.tensor_name] = (t + noise).to(tensors[mod.tensor_name].dtype)
            elif mod.operation == "zero":
                indices = mod.parameters.get("indices", [])
                if indices:
                    for idx in indices:
                        tensors[mod.tensor_name].view(-1)[idx] = 0
                else:
                    tensors[mod.tensor_name] = torch.zeros_like(tensors[mod.tensor_name])
            else:
                return False

            tmp_path = f"{self._working_copy_path}.tmp"
            save_file(tensors, tmp_path)
            os.replace(tmp_path, self._working_copy_path)
            mod.applied = True
            return True

        except Exception as e:
            print(f"WeightEditor apply error: {e}")
            return False

    def revert_working_copy(self) -> bool:
        """Restore working copy from original source."""
        if not self._source_path or not self._working_copy_path:
            return False
        try:
            shutil.copy2(self._source_path, self._working_copy_path)
            for mod in self._modifications:
                mod.applied = False
                mod.reverted = True
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------ #
    # Status
    # ------------------------------------------------------------------ #

    def status(self) -> dict:
        return {
            "source": self._source_path,
            "working_copy": self._working_copy_path,
            "modifications": len(self._modifications),
            "applied": sum(1 for m in self._modifications if m.applied),
        }

    def list_modifications(self) -> list[dict]:
        return [asdict(m) for m in self._modifications]
