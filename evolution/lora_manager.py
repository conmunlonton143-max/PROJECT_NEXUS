"""
PROJECT NEXUS — LoRA Manager
Manage LoRA adapter creation, training, evaluation, and checkpoint saving.
Uses PEFT + PyTorch.
"""
from __future__ import annotations
import os
import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional, Callable


LORA_DIR = Path("D:/PROJECT_NEXUS/checkpoints/lora")


@dataclass
class LoRAConfig:
    r: int = 16                     # Rank
    lora_alpha: int = 32
    target_modules: list[str] = field(default_factory=lambda: ["q_proj", "v_proj"])
    lora_dropout: float = 0.05
    bias: str = "none"
    task_type: str = "CAUSAL_LM"


@dataclass
class LoRACheckpoint:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    base_model: str = ""
    adapter_path: str = ""
    config: dict = field(default_factory=dict)
    training_examples: int = 0
    benchmark_score: float = 0.0
    created_at: float = field(default_factory=time.time)
    active: bool = False
    notes: str = ""


class LoRAManager:
    """
    Manages LoRA adapters for Project Nexus self-improvement.

    Phase A of Weight Lab:
    - Create adapters from PEFT
    - Train on approved correction examples
    - Evaluate and compare adapters
    - Never modifies the base model weights
    """

    def __init__(self):
        LORA_DIR.mkdir(parents=True, exist_ok=True)
        self._checkpoints: list[LoRACheckpoint] = []
        self._active_model = None
        self._active_tokenizer = None
        self._active_peft_model = None
        self._load_registry()

    def is_peft_available(self) -> bool:
        try:
            import peft
            return True
        except ImportError:
            return False

    def is_transformers_available(self) -> bool:
        try:
            import transformers
            return True
        except ImportError:
            return False

    # ------------------------------------------------------------------ #
    # Adapter creation
    # ------------------------------------------------------------------ #

    def create_adapter(
        self,
        base_model_path: str,
        config: Optional[LoRAConfig] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Optional[LoRACheckpoint]:
        """Create a new LoRA adapter on a base HF model (not GGUF)."""
        def _log(msg):
            if log_callback:
                log_callback(msg)

        if not self.is_peft_available():
            _log("ERROR: PEFT not installed. Run: pip install peft")
            return None

        if not self.is_transformers_available():
            _log("ERROR: Transformers not installed.")
            return None

        cfg = config or LoRAConfig()
        _log(f"Creating LoRA adapter (rank={cfg.r}) for {os.path.basename(base_model_path)}")

        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer
            from peft import LoraConfig as PeftLoraConfig, get_peft_model, TaskType

            _log("Loading base model...")
            tokenizer = AutoTokenizer.from_pretrained(base_model_path)
            model = AutoModelForCausalLM.from_pretrained(
                base_model_path,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                device_map="auto",
            )

            peft_config = PeftLoraConfig(
                r=cfg.r,
                lora_alpha=cfg.lora_alpha,
                target_modules=cfg.target_modules,
                lora_dropout=cfg.lora_dropout,
                bias=cfg.bias,
                task_type=TaskType.CAUSAL_LM,
            )
            peft_model = get_peft_model(model, peft_config)
            trainable, total = peft_model.get_nb_trainable_parameters()
            _log(f"Trainable params: {trainable:,} / {total:,} ({trainable/total*100:.2f}%)")

            self._active_model = peft_model
            self._active_tokenizer = tokenizer

            checkpoint = LoRACheckpoint(
                base_model=base_model_path,
                config=asdict(cfg),
            )
            self._checkpoints.append(checkpoint)
            _log(f"Adapter created: ID={checkpoint.id}")
            return checkpoint

        except Exception as e:
            _log(f"LoRA creation error: {e}")
            return None

    # ------------------------------------------------------------------ #
    # Training
    # ------------------------------------------------------------------ #

    def train_on_examples(
        self,
        checkpoint_id: str,
        examples: list[dict],  # [{"input": str, "output": str}]
        epochs: int = 1,
        learning_rate: float = 2e-4,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> bool:
        """Train the active LoRA adapter on a small set of corrected examples."""
        def _log(msg):
            if log_callback:
                log_callback(msg)

        if not self._active_peft_model and not self._active_model:
            _log("No active adapter. Create one first.")
            return False

        if not examples:
            _log("No training examples provided.")
            return False

        _log(f"Training on {len(examples)} examples, {epochs} epoch(s)...")

        try:
            import torch
            from torch.optim import AdamW

            model = self._active_peft_model or self._active_model
            tokenizer = self._active_tokenizer
            optimizer = AdamW(model.parameters(), lr=learning_rate)
            model.train()

            for epoch in range(epochs):
                total_loss = 0.0
                for i, ex in enumerate(examples):
                    text = f"{ex['input']}\n{ex['output']}"
                    inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
                    if torch.cuda.is_available():
                        inputs = {k: v.cuda() for k, v in inputs.items()}
                    outputs = model(**inputs, labels=inputs["input_ids"])
                    loss = outputs.loss
                    loss.backward()
                    optimizer.step()
                    optimizer.zero_grad()
                    total_loss += loss.item()
                _log(f"Epoch {epoch+1}/{epochs} | Avg Loss: {total_loss/len(examples):.4f}")

            _log("Training complete.")
            return True

        except Exception as e:
            _log(f"Training error: {e}")
            return False

    # ------------------------------------------------------------------ #
    # Saving / loading
    # ------------------------------------------------------------------ #

    def save_adapter(
        self,
        checkpoint_id: str,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Optional[str]:
        """Save the LoRA adapter weights to disk."""
        def _log(msg):
            if log_callback:
                log_callback(msg)

        model = self._active_peft_model or self._active_model
        if not model:
            _log("No model to save.")
            return None

        checkpoint = next((c for c in self._checkpoints if c.id == checkpoint_id), None)
        if not checkpoint:
            _log("Checkpoint not found.")
            return None

        save_path = LORA_DIR / checkpoint_id
        try:
            model.save_pretrained(str(save_path))
            self._active_tokenizer.save_pretrained(str(save_path))
            checkpoint.adapter_path = str(save_path)
            self._save_registry()
            _log(f"Adapter saved to {save_path}")
            return str(save_path)
        except Exception as e:
            _log(f"Save error: {e}")
            return None

    # ------------------------------------------------------------------ #
    # Registry
    # ------------------------------------------------------------------ #

    def list_checkpoints(self) -> list[dict]:
        return [asdict(c) for c in self._checkpoints]

    def _save_registry(self):
        path = LORA_DIR / "registry.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump([asdict(c) for c in self._checkpoints], f, indent=2)

    def _load_registry(self):
        path = LORA_DIR / "registry.json"
        if not path.exists():
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._checkpoints = [LoRACheckpoint(**d) for d in data]
        except Exception:
            pass
