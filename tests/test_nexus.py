"""
PROJECT NEXUS — Comprehensive Automated Test Suite
Tests hardware detection, CUDA, token optimizer, memory, self-diagnosis,
sandbox, weight editor, checkpoints, evolution loop, bridge, and GUI startup.
"""
from __future__ import annotations
import os
import sys
import json
import tempfile
from pathlib import Path
import pytest

ROOT = Path("D:/PROJECT_NEXUS")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_hardware_detector():
    from core.hardware_detector import HardwareDetector
    det = HardwareDetector()
    rep = det.detect_all()
    assert rep.cpu.physical_cores >= 1
    assert rep.cpu.logical_cores >= rep.cpu.physical_cores
    assert rep.ram.total_gb > 1.0
    assert len(rep.drives) >= 1
    assert det.get_vram_budget_gb() >= 0.0


def test_cuda_availability():
    import torch
    assert torch.cuda.is_available(), "CUDA must be available on RTX 5060"
    assert torch.cuda.device_count() >= 1
    x = torch.randn(64, 64, device="cuda")
    y = x @ x.T
    assert y.shape == (64, 64)


def test_token_optimizer_and_context():
    from core.token_optimizer import TokenOptimizer
    from core.context_manager import ContextManager

    opt = TokenOptimizer(max_context_tokens=200, max_output_tokens=50)
    compressed = opt.compress_prompt("Hello   world\n\n\n\nNext line")
    assert "   " not in compressed
    assert "\n\n\n" not in compressed

    msgs = [
        {"role": "system", "content": "You are NEXUS."},
        {"role": "user", "content": "Repeated message " * 5},
        {"role": "user", "content": "Repeated message " * 5},
        {"role": "assistant", "content": "Reply 1 " * 20},
        {"role": "user", "content": "Latest question"},
    ]
    deduped = opt.deduplicate_messages(msgs)
    assert len(deduped) == 4

    optimized = opt.optimize_messages(msgs)
    assert optimized[0]["role"] == "system"
    assert optimized[-1]["content"] == "Latest question"

    ctx = ContextManager(max_context_tokens=500, max_output_tokens=100, keep_recent_turns=1)
    ctx.new_conversation("t1", "System")
    for i in range(6):
        ctx.add_message("user", f"Question {i} " * 20, "t1")
        ctx.add_message("assistant", f"Answer {i} " * 20, "t1")
    built = ctx.build_messages("t1")
    assert built[0]["role"] == "system"


def test_memory_systems(tmp_path):
    from memory.memory_manager import MemoryManager, MemoryType
    from memory.knowledge_database import KnowledgeDatabase
    from memory.vector_store import VectorStore
    from memory.error_database import ErrorDatabase

    mm = MemoryManager(db_path=tmp_path / "mem.db")
    eid = mm.store("Python uses indentation", MemoryType.LONG_TERM, key="py_indent", importance=0.9)
    entry = mm.get(eid)
    assert entry is not None
    assert "indentation" in entry.content
    assert len(mm.search("indentation")) == 1
    mm.set_short_term("task", "test")
    assert mm.get_short_term("task") == "test"
    mm.clear_short_term()
    assert mm.get_short_term("task") is None
    mm.close()

    kdb = KnowledgeDatabase(db_path=tmp_path / "know.db")
    kdb.store_fact("test.key", "test.val")
    assert kdb.get_fact("test.key") == "test.val"
    kdb.close()

    vs = VectorStore(db_path=tmp_path / "vec.json")
    vs.add("v1", "PyTorch CUDA GPU acceleration")
    vs.add("v2", "Baking chocolate cake recipe")
    hits = vs.search("GPU CUDA PyTorch", top_k=1)
    assert hits[0]["id"] == "v1"

    edb = ErrorDatabase(db_path=tmp_path / "err.db")
    edb.add_record({
        "id": "E1",
        "task": "add numbers",
        "response": "2+2=5",
        "error_category": "calculation",
        "error_description": "wrong sum",
        "severity": 2,
    })
    assert edb.stats()["total"] == 1
    edb.close()


def test_self_diagnosis(tmp_path):
    from core.self_diagnosis import SelfDiagnosisEngine, ErrorCategory

    diag = SelfDiagnosisEngine(db_path=tmp_path / "diag.json")
    # Python syntax/runtime error detection
    rec = diag.diagnose(
        "Write python code",
        "```python\nprint(undefined_var_xyz)\n```",
        run_code=True,
    )
    assert rec.error_category == ErrorCategory.PYTHON_ERROR
    assert rec.severity == 2

    # Calculation error detection
    rec2 = diag.diagnose("Compute 2+2", "Clearly 2 + 2 = 5", run_code=False)
    assert rec2.error_category == ErrorCategory.CALCULATION


def test_sandbox_and_patches(tmp_path):
    from sandbox.execution_manager import ExecutionManager, Permission

    em = ExecutionManager()
    # Safe code runs
    res_ok = em.execute("print(6 * 7)")
    assert res_ok.success
    assert "42" in res_ok.stdout
    assert res_ok.permission_level == Permission.SAFE

    # Dangerous code blocked by default
    res_blk = em.execute("import os; os.system('whoami')")
    assert res_blk.was_blocked
    assert not res_blk.success


def test_weight_editor_and_checkpoint_rollback(tmp_path):
    import torch
    from safetensors.torch import save_file, load_file
    from evolution.weight_editor import WeightEditor
    from evolution.checkpoint_manager import ExperimentTracker

    orig_path = tmp_path / "model.safetensors"
    save_file({"layer.weight": torch.ones(4, 4)}, str(orig_path))

    editor = WeightEditor()
    tensors = editor.load_for_inspection(str(orig_path))
    assert len(tensors) == 1
    assert tensors[0].name == "layer.weight"
    assert tensors[0].mean == pytest.approx(1.0)

    copy_path = editor.create_working_copy(str(orig_path))
    assert copy_path is not None
    mod = editor.propose_modification("layer.weight", "scale", {"factor": 2.0})
    assert editor.apply_modification(mod.id)

    import gc
    from safetensors import safe_open
    with safe_open(copy_path, framework="pt", device="cpu") as f:
        modified_mean = float(f.get_tensor("layer.weight").mean())
    assert modified_mean == pytest.approx(2.0)
    # Original untouched
    with safe_open(str(orig_path), framework="pt", device="cpu") as f:
        orig_mean = float(f.get_tensor("layer.weight").mean())
    assert orig_mean == pytest.approx(1.0)

    gc.collect()
    # Revert
    assert editor.revert_working_copy()
    with safe_open(copy_path, framework="pt", device="cpu") as f:
        reverted_mean = float(f.get_tensor("layer.weight").mean())
    assert reverted_mean == pytest.approx(1.0)

    # Checkpoint rollback
    tracker = ExperimentTracker()
    cp = tracker.register_checkpoint("test_cp", str(orig_path), benchmark_score=0.85)
    restore_target = tmp_path / "restored.safetensors"
    assert tracker.rollback_to(cp.id, str(restore_target))
    assert restore_target.exists()


def test_evolution_engine():
    from evolution.evolution_engine import EvolutionEngine
    evo = EvolutionEngine()
    obs = evo.observe([
        {"error_category": "python_error"},
        {"error_category": "python_error"},
    ])
    diag = evo.diagnose(obs)
    assert diag["viable"] is True
    exp = evo.propose(diag)
    assert exp is not None
    evo.start_experiment(exp.id)
    evo.record_benchmark(exp.id, "before", {"python": 0.50, "math": 0.70})
    evo.record_benchmark(exp.id, "after", {"python": 0.75, "math": 0.70})
    ev = evo.evaluate(exp.id)
    assert ev["decision"] == "accept"
    evo.accept(exp.id)


def test_model_manager_catalog():
    from core.model_manager import ModelManager
    mm = ModelManager()
    cat = mm.catalog()
    assert len(cat) >= 4
    assert mm.get_catalog_entry("qwen2.5-7b-instruct-q4_k_m") is not None


def test_web_search():
    from core.web_search import WebSearchEngine
    ws = WebSearchEngine()
    ctx_str = ws.format_context("Python programming language", max_results=2)
    assert "KẾT QUẢ TRA MẠNG" in ctx_str


def test_dataset_builder_and_mobile_worker(tmp_path):
    from evolution.dataset_builder import EvolutionDatasetBuilder
    from core.nexus_context import get_nexus_context
    from core.task_worker import MobileTaskWorker
    from memory.memory_manager import MemoryType

    db = EvolutionDatasetBuilder(output_dir=tmp_path / "ds")
    res = db.build_from_records([{"task": "1+1=?", "correction_proposal": "2"}])
    assert res["counts"]["train"] >= 1

    ctx = get_nexus_context()
    ctx.memory_manager.store("tra Python 3.11", MemoryType.SHORT_TERM, key="mobile_task")
    worker = MobileTaskWorker(ctx)
    assert worker.process_once() >= 1


def test_gui_startup():
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    from app.main import NexusMainWindow, NEXUS_STYLESHEET

    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(NEXUS_STYLESHEET)
    win = NexusMainWindow()
    assert len(win._pages) == 9
    win.close()
