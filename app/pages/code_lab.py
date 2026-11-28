"""
PROJECT NEXUS — Page 6: Code Laboratory
Inspect project source, run sandboxed code, analyze tracebacks, preview/apply/rollback patches.
"""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QPlainTextEdit, QSplitter, QMessageBox,
)
from PySide6.QtCore import Qt
from core.nexus_context import get_nexus_context


class CodeLabPage(QWidget):
    def __init__(self):
        super().__init__()
        self.ctx = get_nexus_context()
        self._last_patch_id = ""
        self._build_ui()
        self._refresh_files()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        title = QLabel("Code Laboratory & Sandbox")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        hdr.addWidget(title)
        hdr.addStretch()

        self._file_combo = QComboBox()
        self._file_combo.setMinimumWidth(260)
        self._file_combo.currentTextChanged.connect(self._load_file)
        hdr.addWidget(self._file_combo)

        run_btn = QPushButton("▶ Run in Sandbox")
        run_btn.setObjectName("primary")
        run_btn.clicked.connect(self._run_sandbox)
        hdr.addWidget(run_btn)

        diag_btn = QPushButton("🔍 Self-Diagnose")
        diag_btn.clicked.connect(self._diagnose_code)
        hdr.addWidget(diag_btn)

        test_btn = QPushButton("✓ Run Pytest")
        test_btn.clicked.connect(self._run_pytest)
        hdr.addWidget(test_btn)

        patch_btn = QPushButton("Save Patch")
        patch_btn.clicked.connect(self._save_patch)
        hdr.addWidget(patch_btn)

        rollback_btn = QPushButton("↺ Rollback")
        rollback_btn.setObjectName("danger")
        rollback_btn.clicked.connect(self._rollback_patch)
        hdr.addWidget(rollback_btn)
        root.addLayout(hdr)

        splitter = QSplitter(Qt.Vertical)
        self._editor = QPlainTextEdit()
        self._editor.setStyleSheet("font-family: 'Consolas', monospace; font-size: 13px;")
        splitter.addWidget(self._editor)

        self._output = QPlainTextEdit()
        self._output.setReadOnly(True)
        self._output.setPlaceholderText("Sandbox execution output, diagnosis, and test results appear here...")
        self._output.setStyleSheet("font-family: 'Consolas', monospace; font-size: 12px; color: #00D4FF;")
        splitter.addWidget(self._output)
        splitter.setSizes([450, 220])
        root.addWidget(splitter, stretch=1)

    def _refresh_files(self):
        files = self.ctx.self_coding.list_source_files()
        self._file_combo.clear()
        self._file_combo.addItems(files)

    def _load_file(self, rel_path: str):
        if not rel_path:
            return
        content = self.ctx.self_coding.read_file(rel_path)
        if content is not None:
            self._editor.setPlainText(content)

    def _run_sandbox(self):
        code = self._editor.toPlainText()
        res = self.ctx.execution_manager.execute(code, timeout=15)
        if res.was_blocked:
            self._output.setPlainText(f"[BLOCKED] {res.block_reason}")
        else:
            self._output.setPlainText(
                f"Exit: {res.returncode} | Time: {res.duration_sec}s | Perm: {res.permission_level}\n"
                f"--- STDOUT ---\n{res.stdout}\n--- STDERR ---\n{res.stderr}"
            )

    def _diagnose_code(self):
        code = f"```python\n{self._editor.toPlainText()}\n```"
        rec = self.ctx.diagnosis_engine.diagnose("Execute Python script", code, run_code=True)
        self._output.setPlainText(
            f"Category: {rec.error_category} | Severity: {rec.severity}\n"
            f"Description: {rec.error_description}\n"
            f"Proposal:\n{rec.correction_proposal}"
        )

    def _run_pytest(self):
        res = self.ctx.self_coding.run_tests()
        self._output.setPlainText(
            f"Pytest Exit: {res['returncode']}\n{res['stdout']}\n{res['stderr']}"
        )

    def _save_patch(self):
        target = self._file_combo.currentText()
        if not target:
            return
        new_code = self._editor.toPlainText()
        err = self.ctx.self_coding.syntax_check(new_code)
        if err:
            QMessageBox.warning(self, "Syntax Error", err)
            return
        patch = self.ctx.patch_manager.create(target, new_code, "Edited in Code Lab")
        reply = QMessageBox.question(
            self, "Apply Patch?",
            f"Apply patch {patch.id} to {target}?\n\n{patch.diff[:600]}",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.ctx.patch_manager.apply(patch.id)
            self._last_patch_id = patch.id
            self._output.setPlainText(f"Patch {patch.id} applied to {target}.")

    def _rollback_patch(self):
        if self._last_patch_id and self.ctx.patch_manager.rollback(self._last_patch_id):
            self._output.setPlainText(f"Rolled back patch {self._last_patch_id}.")
            self._load_file(self._file_combo.currentText())
        else:
            self._output.setPlainText("No recent patch to roll back.")
