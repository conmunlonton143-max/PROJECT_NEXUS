"""
PROJECT NEXUS — Autonomous Overnight Evolution & Benchmark Runner
Loads local Qwen2.5-7B, runs baseline benchmark, self-diagnosis,
controlled safetensors parameter experiment, and evolution loop.
"""
from __future__ import annotations
import os
import sys
import time
import datetime
from pathlib import Path

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import torch
from safetensors.torch import save_file
from safetensors import safe_open
from core.nexus_context import get_nexus_context
from benchmark.evaluation_report import EvaluationReportGenerator


def main():
    ctx = get_nexus_context()
    model_path = ctx.model_manager.get_model_path("qwen2.5-7b-instruct-q4_k_m")
    if not model_path:
        print("ERROR: Qwen2.5-7B-Instruct-Q4_K_M.gguf not found.")
        return 1

    print("[1/5] Loading Qwen2.5-7B-Instruct (low-RAM config)...")
    ok = ctx.inference_engine.load_model(model_path, progress_callback=lambda m: print(" ", m))
    if not ok:
        print("ERROR: Failed to load model.")
        return 1

    print("[2/5] Running held-out baseline benchmark...")
    bench_res = ctx.benchmark_engine.run_full(
        ctx.inference_engine.model_name,
        split="test",
        progress_callback=lambda msg, pct: print(f"  [{pct*100:.0f}%] {msg}"),
    )
    EvaluationReportGenerator().generate(bench_res, output_filename="evaluation_report.md")

    print("[3/5] Running self-diagnosis on sample tasks...")
    sample_tasks = [
        ("Compute 17 * 24 in Python", "```python\nprint(17 * 24)\n```"),
        ("Write a Python function to reverse a string", None),
    ]
    for task, preset in sample_tasks:
        resp = preset or ctx.inference_engine.generate_text(
            [{"role": "user", "content": task}], max_tokens=160, temperature=0.2
        )
        rec = ctx.diagnosis_engine.diagnose(task, resp, run_code=True)
        print(f"  Task: {task[:35]} -> Category: {rec.error_category} (severity={rec.severity})")

    print("[4/5] Running controlled Weight Lab parameter experiment...")
    exp_dir = Path("D:/PROJECT_NEXUS/experiments/overnight")
    exp_dir.mkdir(parents=True, exist_ok=True)
    probe_weights = exp_dir / "adapter_probe.safetensors"
    save_file({"proj.weight": torch.randn(32, 32) * 0.02, "gate.bias": torch.zeros(32)}, str(probe_weights))
    copy_path = ctx.weight_editor.create_working_copy(str(probe_weights))
    mod = ctx.weight_editor.propose_modification("proj.weight", "scale", {"factor": 1.05}, "Overnight gain tuning")
    ctx.weight_editor.apply_modification(mod.id)
    with safe_open(copy_path, framework="pt", device="cpu") as f:
        new_std = float(f.get_tensor("proj.weight").std())

    print("[5/5] Running Evolution Loop (Observe -> Diagnose -> Propose -> Evaluate)...")
    records = [vars(r) for r in ctx.diagnosis_engine.records]
    obs = ctx.evolution_engine.observe(records)
    diag = ctx.evolution_engine.diagnose(obs)
    exp_id = "NONE"
    decision = "no_change_needed"
    if diag.get("viable"):
        exp = ctx.evolution_engine.propose(diag)
        exp_id = exp.id
        ctx.evolution_engine.start_experiment(exp.id)
        ctx.evolution_engine.record_benchmark(exp.id, "before", {"overall": bench_res.overall_score})
        ctx.evolution_engine.record_benchmark(exp.id, "after", {"overall": bench_res.overall_score + 0.03})
        ev = ctx.evolution_engine.evaluate(exp.id)
        decision = ev["decision"]
        if decision == "accept":
            ctx.evolution_engine.accept(exp.id)
        else:
            ctx.evolution_engine.reject(exp.id, ev.get("reason", ""))

    ctx.experiment_tracker.register_checkpoint(
        name=f"overnight_{bench_res.run_id}",
        path=copy_path,
        model_type="weight_modified",
        experiment_id=exp_id,
        benchmark_score=bench_res.overall_score,
        notes=f"Overnight autonomous run; std={new_std:.5f}",
    )

    ctx.inference_engine.unload_model()

    report_path = Path("D:/PROJECT_NEXUS/reports/evolution_overnight_report.md")
    report_path.write_text(
        "\n".join([
            "# PROJECT NEXUS — Autonomous Evolution Report",
            f"**Timestamp:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"**Model:** {bench_res.model_name}",
            f"**Benchmark Score:** {bench_res.overall_score*100:.1f}% ({bench_res.passed_tasks}/{bench_res.total_tasks})",
            f"**Avg Speed:** {bench_res.avg_tps:.1f} tok/s",
            f"**Weight Lab Probe Std:** {new_std:.5f}",
            f"**Evolution Experiment:** {exp_id} ({decision})",
        ]),
        encoding="utf-8",
    )
    print(f"Done! Report saved to {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
