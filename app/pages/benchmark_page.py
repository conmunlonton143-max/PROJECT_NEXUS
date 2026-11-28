"""
PROJECT NEXUS — Page 7: Benchmark
Run independent evaluations across 8 categories and inspect history.
"""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QProgressBar,
)
from PySide6.QtCore import QThread, Signal
from core.nexus_context import get_nexus_context
from benchmark.evaluation_report import EvaluationReportGenerator


class BenchmarkWorker(QThread):
    progress = Signal(str, float)
    done = Signal(object)

    def __init__(self, ctx, model_name: str):
        super().__init__()
        self.ctx = ctx
        self.model_name = model_name

    def run(self):
        res = self.ctx.benchmark_engine.run_full(
            self.model_name,
            split="test",
            progress_callback=lambda msg, pct: self.progress.emit(msg, pct),
        )
        self.done.emit(res)


class BenchmarkPage(QWidget):
    def __init__(self):
        super().__init__()
        self.ctx = get_nexus_context()
        self._worker = None
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        title = QLabel("Benchmark & Evaluation Suite")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        hdr.addWidget(title)
        hdr.addStretch()

        self._run_btn = QPushButton("▶ Run Held-Out Benchmark")
        self._run_btn.setObjectName("primary")
        self._run_btn.clicked.connect(self._run_benchmark)
        hdr.addWidget(self._run_btn)
        root.addLayout(hdr)

        self._status_lbl = QLabel("Load a model in Models before running live benchmarks.")
        self._status_lbl.setStyleSheet("color: #00D4FF; font-size: 12px;")
        root.addWidget(self._status_lbl)

        self._prog = QProgressBar()
        self._prog.setRange(0, 100)
        self._prog.setVisible(False)
        root.addWidget(self._prog)

        self._table = QTableWidget(0, 10)
        self._table.setHorizontalHeaderLabels([
            "Run ID", "Model", "Overall", "Python", "Logic",
            "Math", "Instr", "Knowledge", "Tok/s", "VRAM(GB)",
        ])
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        root.addWidget(self._table, stretch=1)

    def _run_benchmark(self):
        if not self.ctx.inference_engine.is_loaded:
            self._status_lbl.setText("ERROR: Load a model first in Models.")
            return
        self._run_btn.setEnabled(False)
        self._prog.setVisible(True)
        self._worker = BenchmarkWorker(self.ctx, self.ctx.inference_engine.model_name)
        self._worker.progress.connect(lambda msg, pct: (
            self._status_lbl.setText(msg),
            self._prog.setValue(int(pct * 100)),
        ))
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, res):
        self._run_btn.setEnabled(True)
        self._prog.setVisible(False)
        EvaluationReportGenerator().generate(res)
        self._status_lbl.setText(
            f"Run {res.run_id} finished: Overall {res.overall_score*100:.1f}% ({res.passed_tasks}/{res.total_tasks} passed)"
        )
        self.refresh()

    def refresh(self):
        history = self.ctx.benchmark_engine.get_history()
        self._table.setRowCount(len(history))
        for r, item in enumerate(reversed(history)):
            self._table.setItem(r, 0, QTableWidgetItem(item["run_id"]))
            self._table.setItem(r, 1, QTableWidgetItem(item["model_name"]))
            self._table.setItem(r, 2, QTableWidgetItem(f"{item['overall_score']*100:.1f}%"))
            self._table.setItem(r, 3, QTableWidgetItem(f"{item['python_programming']*100:.0f}%"))
            self._table.setItem(r, 4, QTableWidgetItem(f"{item['logic_reasoning']*100:.0f}%"))
            self._table.setItem(r, 5, QTableWidgetItem(f"{item['mathematics']*100:.0f}%"))
            self._table.setItem(r, 6, QTableWidgetItem(f"{item['instruction_following']*100:.0f}%"))
            self._table.setItem(r, 7, QTableWidgetItem(f"{item['general_knowledge']*100:.0f}%"))
            self._table.setItem(r, 8, QTableWidgetItem(f"{item['avg_tps']:.1f}"))
            self._table.setItem(r, 9, QTableWidgetItem(f"{item['vram_gb']:.2f}"))
