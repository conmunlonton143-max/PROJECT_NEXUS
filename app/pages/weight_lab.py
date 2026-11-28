"""
PROJECT NEXUS — Page 5: Weight Lab
Inspect safetensors tensors, create safe working copies, apply controlled edits, and rollback.
"""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog,
    QComboBox, QDoubleSpinBox, QMessageBox,
)
from core.nexus_context import get_nexus_context


class WeightLabPage(QWidget):
    def __init__(self):
        super().__init__()
        self.ctx = get_nexus_context()
        self._current_file = ""
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        title = QLabel("Self-Evolving Weight Lab (Safetensors)")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        hdr.addWidget(title)
        hdr.addStretch()

        open_btn = QPushButton("Open .safetensors...")
        open_btn.setObjectName("primary")
        open_btn.clicked.connect(self._open_safetensors)
        hdr.addWidget(open_btn)

        copy_btn = QPushButton("Create Safe Copy")
        copy_btn.clicked.connect(self._create_copy)
        hdr.addWidget(copy_btn)

        revert_btn = QPushButton("↺ Rollback Copy")
        revert_btn.setObjectName("danger")
        revert_btn.clicked.connect(self._rollback)
        hdr.addWidget(revert_btn)
        root.addLayout(hdr)

        self._status_lbl = QLabel("Select a .safetensors file to inspect tensors read-only. Original is never overwritten.")
        self._status_lbl.setStyleSheet("color: #00D4FF; font-size: 12px;")
        root.addWidget(self._status_lbl)

        # Modification bar
        mod_bar = QHBoxLayout()
        mod_bar.addWidget(QLabel("Op:"))
        self._op_combo = QComboBox()
        self._op_combo.addItems(["scale", "noise"])
        mod_bar.addWidget(self._op_combo)

        mod_bar.addWidget(QLabel("Param:"))
        self._param_spin = QDoubleSpinBox()
        self._param_spin.setRange(0.0001, 2.0)
        self._param_spin.setDecimals(4)
        self._param_spin.setValue(1.001)
        mod_bar.addWidget(self._param_spin)

        apply_btn = QPushButton("Apply to Selected Tensor (Copy Only)")
        apply_btn.clicked.connect(self._apply_mod)
        mod_bar.addWidget(apply_btn)
        mod_bar.addStretch()
        root.addLayout(mod_bar)

        # Tensor table
        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(["Tensor Name", "Shape", "Dtype", "Size (MB)", "Mean", "Std"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        root.addWidget(self._table, stretch=1)

    def _open_safetensors(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Safetensors File", "D:/PROJECT_NEXUS",
            "Safetensors (*.safetensors);;All Files (*)"
        )
        if not path:
            return
        self._current_file = path
        tensors = self.ctx.weight_editor.load_for_inspection(path)
        self._table.setRowCount(len(tensors))
        for r, t in enumerate(tensors):
            self._table.setItem(r, 0, QTableWidgetItem(t.name))
            self._table.setItem(r, 1, QTableWidgetItem(str(t.shape)))
            self._table.setItem(r, 2, QTableWidgetItem(t.dtype))
            self._table.setItem(r, 3, QTableWidgetItem(f"{t.size_mb:.3f}"))
            self._table.setItem(r, 4, QTableWidgetItem(f"{t.mean:.6f}"))
            self._table.setItem(r, 5, QTableWidgetItem(f"{t.std:.6f}"))
        self._status_lbl.setText(f"Inspecting {len(tensors)} tensors from {path}")

    def _create_copy(self):
        if not self._current_file:
            QMessageBox.information(self, "Weight Lab", "Open a .safetensors file first.")
            return
        copy_path = self.ctx.weight_editor.create_working_copy(self._current_file)
        if copy_path:
            self._status_lbl.setText(f"Working copy created: {copy_path}")

    def _apply_mod(self):
        row = self._table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Weight Lab", "Select a tensor row first.")
            return
        tensor_name = self._table.item(row, 0).text()
        op = self._op_combo.currentText()
        val = self._param_spin.value()
        params = {"factor": val} if op == "scale" else {"scale": val}
        mod = self.ctx.weight_editor.propose_modification(tensor_name, op, params, "GUI experiment")
        ok = self.ctx.weight_editor.apply_modification(mod.id)
        if ok:
            self._status_lbl.setText(f"Applied {op}({val}) to {tensor_name} on working copy.")
        else:
            self._status_lbl.setText("Create a Safe Copy first before applying modifications.")

    def _rollback(self):
        if self.ctx.weight_editor.revert_working_copy():
            self._status_lbl.setText("Working copy reverted to original weights.")
        else:
            self._status_lbl.setText("No working copy to revert.")
