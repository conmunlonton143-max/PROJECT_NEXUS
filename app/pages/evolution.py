"""
PROJECT NEXUS — Page 4: Self-Evolution
Shows evolution loop stage, detected errors, proposals, and experiment history.
"""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
)
from core.nexus_context import get_nexus_context


class EvolutionPage(QWidget):
    def __init__(self):
        super().__init__()
        self.ctx = get_nexus_context()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        title = QLabel("Self-Evolution Engine")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        hdr.addWidget(title)
        hdr.addStretch()

        cycle_btn = QPushButton("▶ Run Observe → Diagnose → Propose")
        cycle_btn.setObjectName("primary")
        cycle_btn.clicked.connect(self._run_cycle)
        hdr.addWidget(cycle_btn)

        refresh_btn = QPushButton("↻ Refresh")
        refresh_btn.clicked.connect(self.refresh)
        hdr.addWidget(refresh_btn)
        root.addLayout(hdr)

        # Stage banner
        banner = QFrame()
        banner.setStyleSheet("background-color: #131325; border: 1px solid #222244; border-radius: 8px; padding: 12px;")
        bl = QHBoxLayout(banner)
        self._stage_lbl = QLabel("Stage: IDLE")
        self._stage_lbl.setStyleSheet("color: #00D4FF; font-size: 14px; font-weight: 700; border: none;")
        bl.addWidget(self._stage_lbl)
        self._summary_lbl = QLabel("Experiments: 0 | Errors Logged: 0")
        self._summary_lbl.setStyleSheet("color: #C0C0E8; font-size: 13px; border: none;")
        bl.addStretch()
        bl.addWidget(self._summary_lbl)
        root.addWidget(banner)

        # Experiment table
        exp_lbl = QLabel("EXPERIMENT HISTORY")
        exp_lbl.setStyleSheet("color: #8080B0; font-size: 11px; font-weight: 700;")
        root.addWidget(exp_lbl)

        self._exp_table = QTableWidget(0, 5)
        self._exp_table.setHorizontalHeaderLabels(["ID", "Type", "Description", "Status", "Accepted"])
        self._exp_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        root.addWidget(self._exp_table, stretch=1)

        # Error records table
        err_lbl = QLabel("DIAGNOSED ERRORS")
        err_lbl.setStyleSheet("color: #8080B0; font-size: 11px; font-weight: 700;")
        root.addWidget(err_lbl)

        self._err_table = QTableWidget(0, 4)
        self._err_table.setHorizontalHeaderLabels(["ID", "Category", "Description", "Severity"])
        self._err_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        root.addWidget(self._err_table, stretch=1)

    def refresh(self):
        stats = self.ctx.evolution_engine.get_stats()
        err_sum = self.ctx.diagnosis_engine.get_error_summary()
        self._stage_lbl.setText(f"Stage: {stats['current_stage'].upper()}")
        self._summary_lbl.setText(
            f"Experiments: {stats['total_experiments']} (✓ {stats['accepted']} / ✕ {stats['rejected']}) | "
            f"Errors Logged: {err_sum['total_errors']}"
        )

        history = self.ctx.evolution_engine.get_history(50)
        self._exp_table.setRowCount(len(history))
        for r, exp in enumerate(reversed(history)):
            self._exp_table.setItem(r, 0, QTableWidgetItem(exp["id"]))
            self._exp_table.setItem(r, 1, QTableWidgetItem(exp["improvement_type"]))
            self._exp_table.setItem(r, 2, QTableWidgetItem(exp["description"]))
            self._exp_table.setItem(r, 3, QTableWidgetItem(exp["status"]))
            self._exp_table.setItem(r, 4, QTableWidgetItem("✅" if exp["accepted"] else "—"))

        records = self.ctx.diagnosis_engine.records[-50:]
        self._err_table.setRowCount(len(records))
        for r, rec in enumerate(reversed(records)):
            self._err_table.setItem(r, 0, QTableWidgetItem(rec.id))
            self._err_table.setItem(r, 1, QTableWidgetItem(rec.error_category))
            self._err_table.setItem(r, 2, QTableWidgetItem(rec.error_description[:120]))
            self._err_table.setItem(r, 3, QTableWidgetItem(str(rec.severity)))

    def _run_cycle(self):
        records = [vars(r) for r in self.ctx.diagnosis_engine.records]
        obs = self.ctx.evolution_engine.observe(records)
        diag = self.ctx.evolution_engine.diagnose(obs)
        if diag.get("viable"):
            self.ctx.evolution_engine.propose(diag)
        self.refresh()
