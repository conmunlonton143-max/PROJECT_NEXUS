"""
PROJECT NEXUS — Evaluation Report Generator
Generates markdown evaluation reports comparing original, current, and best models.
"""
from __future__ import annotations
import datetime
from pathlib import Path
from typing import Optional
from benchmark.benchmark_engine import BenchmarkResult


class EvaluationReportGenerator:
    """Generates markdown benchmark & evaluation reports."""

    REPORTS_DIR = Path("D:/PROJECT_NEXUS/reports")

    def __init__(self, reports_dir: Optional[Path] = None):
        self.reports_dir = reports_dir or self.REPORTS_DIR
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        current: BenchmarkResult,
        baseline: Optional[BenchmarkResult] = None,
        best: Optional[BenchmarkResult] = None,
        output_filename: str = "evaluation_report.md",
    ) -> Path:
        categories = [
            ("Python Programming", "python_programming"),
            ("Logic Reasoning", "logic_reasoning"),
            ("Mathematics", "mathematics"),
            ("Instruction Following", "instruction_following"),
            ("Error Correction", "error_correction"),
            ("General Knowledge", "general_knowledge"),
            ("Context Retention", "context_retention"),
            ("Token Efficiency", "token_efficiency"),
        ]

        lines = [
            "# PROJECT NEXUS — Benchmark Evaluation Report",
            f"**Generated:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"**Run ID:** `{current.run_id}`",
            f"**Model:** `{current.model_name}`",
            "",
            "## Summary Metrics",
            "| Metric | Value |",
            "|---|---|",
            f"| Overall Score | **{current.overall_score * 100:.1f}%** |",
            f"| Pass Rate | {current.pass_rate * 100:.1f}% ({current.passed_tasks}/{current.total_tasks}) |",
            f"| Error Rate | {current.error_rate * 100:.1f}% |",
            f"| Avg Tokens / Task | {current.avg_tokens_per_task:.1f} |",
            f"| Avg Generation Speed | {current.avg_tps:.1f} tok/s |",
            f"| RAM Used | {current.ram_gb:.2f} GB |",
            f"| VRAM Reserved | {current.vram_gb:.2f} GB |",
            f"| Duration | {current.duration_sec:.1f}s |",
            "",
            "## Category Breakdown",
            "| Category | Original | Current | Best | Delta vs Baseline |",
            "|---|---|---|---|---|",
        ]

        for label, attr in categories:
            cur_val = getattr(current, attr, 0.0)
            base_val = getattr(baseline, attr, cur_val) if baseline else cur_val
            best_val = getattr(best, attr, cur_val) if best else cur_val
            delta = cur_val - base_val
            lines.append(
                f"| {label} | {base_val*100:.1f}% | {cur_val*100:.1f}% | {best_val*100:.1f}% | {delta*100:+.1f}% |"
            )

        out_path = self.reports_dir / output_filename
        out_path.write_text("\n".join(lines), encoding="utf-8")
        return out_path
