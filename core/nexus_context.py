"""
PROJECT NEXUS — Shared Application Context
Holds singleton instances of all core, evolution, memory, benchmark, and sandbox engines
so every GUI page and the CLI/bridge operate on real shared state.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Optional

from core.hardware_detector import HardwareDetector, get_hardware_report
from core.resource_manager import ResourceManager, get_resource_manager
from core.inference_engine import InferenceEngine, InferenceConfig
from core.model_manager import ModelManager
from core.conversation_manager import ConversationManager
from core.self_diagnosis import SelfDiagnosisEngine
from core.self_coding import SelfCodingEngine
from evolution.evolution_engine import EvolutionEngine
from evolution.lora_manager import LoRAManager
from evolution.weight_editor import WeightEditor
from evolution.checkpoint_manager import ExperimentTracker
from benchmark.benchmark_engine import BenchmarkEngine
from memory.memory_manager import MemoryManager
from memory.knowledge_database import KnowledgeDatabase
from memory.vector_store import VectorStore
from sandbox.execution_manager import ExecutionManager
from sandbox.patch_manager import PatchManager

CONFIG_PATH = Path("D:/PROJECT_NEXUS/config/settings.json")


class NexusContext:
    """Central runtime container for PROJECT NEXUS."""

    def __init__(self):
        self.settings = self._load_settings()
        self.hardware_detector = HardwareDetector()
        self.resource_manager: ResourceManager = get_resource_manager()

        inf_cfg = InferenceConfig(
            n_gpu_layers=self.settings.get("n_gpu_layers", -1),
            n_ctx=self.settings.get("n_ctx", 8192),
            n_threads=self.settings.get("n_threads", 6),
            temperature=self.settings.get("temperature", 0.7),
            top_p=self.settings.get("top_p", 0.9),
            max_tokens=self.settings.get("max_output_tokens", 2048),
        )
        self.inference_engine = InferenceEngine(config=inf_cfg)
        self.model_manager = ModelManager(Path(self.settings.get("models_dir", "D:/PROJECT_NEXUS/models")))
        self.conversation_manager = ConversationManager(
            engine=self.inference_engine,
            max_context_tokens=self.settings.get("max_context_tokens", 6000),
            max_output_tokens=self.settings.get("max_output_tokens", 2048),
        )
        self.memory_manager = MemoryManager()
        self.knowledge_db = KnowledgeDatabase()
        self.vector_store = VectorStore()
        self.diagnosis_engine = SelfDiagnosisEngine(inference_engine=self.inference_engine)
        self.self_coding = SelfCodingEngine(
            require_approval=self.settings.get("sandbox_require_approval", True)
        )
        self.execution_manager = ExecutionManager()
        self.patch_manager = PatchManager()
        self.evolution_engine = EvolutionEngine()
        self.lora_manager = LoRAManager()
        self.weight_editor = WeightEditor()
        self.experiment_tracker = ExperimentTracker()
        self.benchmark_engine = BenchmarkEngine(
            inference_fn=lambda msgs: self.inference_engine.generate_text(msgs, max_tokens=512, temperature=0.2),
            acceptance_threshold=self.settings.get("acceptance_threshold", 0.60),
        )

    def _load_settings(self) -> dict:
        if CONFIG_PATH.exists():
            try:
                return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def save_settings(self, new_settings: dict):
        self.settings.update(new_settings)
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(self.settings, indent=2), encoding="utf-8")
        # Propagate live settings
        self.inference_engine.config.n_gpu_layers = self.settings.get("n_gpu_layers", -1)
        self.inference_engine.config.n_ctx = self.settings.get("n_ctx", 8192)
        self.inference_engine.config.n_threads = self.settings.get("n_threads", 6)
        self.inference_engine.config.temperature = self.settings.get("temperature", 0.7)
        self.inference_engine.config.top_p = self.settings.get("top_p", 0.9)
        self.inference_engine.config.max_tokens = self.settings.get("max_output_tokens", 2048)
        self.conversation_manager.context_mgr.max_context_tokens = self.settings.get("max_context_tokens", 6000)
        self.conversation_manager.token_opt.max_context_tokens = self.settings.get("max_context_tokens", 6000)
        self.conversation_manager.token_opt.max_output_tokens = self.settings.get("max_output_tokens", 2048)
        self.self_coding.require_approval = self.settings.get("sandbox_require_approval", True)
        self.benchmark_engine.acceptance_threshold = self.settings.get("acceptance_threshold", 0.60)


_ctx: Optional[NexusContext] = None


def get_nexus_context() -> NexusContext:
    global _ctx
    if _ctx is None:
        _ctx = NexusContext()
    return _ctx
