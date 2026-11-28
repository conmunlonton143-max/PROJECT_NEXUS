"""
PROJECT NEXUS — Page 9: Settings
Configure runtime, GPU offloading, context/token limits, sandbox, and checkpoints.
"""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QSpinBox, QDoubleSpinBox, QCheckBox, QLineEdit,
)
from core.nexus_context import get_nexus_context


class SettingsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.ctx = get_nexus_context()
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        title = QLabel("System & Runtime Settings")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        root.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)
        s = self.ctx.settings

        self._backend = QComboBox()
        self._backend.addItems(["llamacpp", "transformers", "auto"])
        self._backend.setCurrentText(s.get("backend", "llamacpp"))
        form.addRow("Inference Backend:", self._backend)

        self._gpu_layers = QSpinBox()
        self._gpu_layers.setRange(-1, 128)
        self._gpu_layers.setValue(s.get("n_gpu_layers", -1))
        form.addRow("GPU Layers (-1 = all):", self._gpu_layers)

        self._n_ctx = QSpinBox()
        self._n_ctx.setRange(1024, 32768)
        self._n_ctx.setSingleStep(1024)
        self._n_ctx.setValue(s.get("n_ctx", 8192))
        form.addRow("Context Length (n_ctx):", self._n_ctx)

        self._max_ctx_tok = QSpinBox()
        self._max_ctx_tok.setRange(512, 32768)
        self._max_ctx_tok.setSingleStep(512)
        self._max_ctx_tok.setValue(s.get("max_context_tokens", 6000))
        form.addRow("Max Context Tokens:", self._max_ctx_tok)

        self._max_out_tok = QSpinBox()
        self._max_out_tok.setRange(64, 8192)
        self._max_out_tok.setSingleStep(128)
        self._max_out_tok.setValue(s.get("max_output_tokens", 2048))
        form.addRow("Max Output Tokens:", self._max_out_tok)

        self._temp = QDoubleSpinBox()
        self._temp.setRange(0.0, 2.0)
        self._temp.setSingleStep(0.1)
        self._temp.setValue(s.get("temperature", 0.7))
        form.addRow("Default Temperature:", self._temp)

        self._top_p = QDoubleSpinBox()
        self._top_p.setRange(0.0, 1.0)
        self._top_p.setSingleStep(0.05)
        self._top_p.setValue(s.get("top_p", 0.9))
        form.addRow("Default Top-p:", self._top_p)

        self._vram_limit = QDoubleSpinBox()
        self._vram_limit.setRange(1.0, 24.0)
        self._vram_limit.setValue(s.get("vram_limit_gb", 6.5))
        form.addRow("VRAM Limit (GB):", self._vram_limit)

        self._bridge_port = QSpinBox()
        self._bridge_port.setRange(1024, 65535)
        self._bridge_port.setValue(s.get("antigravity_bridge_port", 8765))
        form.addRow("Antigravity Bridge Port:", self._bridge_port)

        self._sandbox_approval = QCheckBox("Require explicit approval for dangerous sandbox operations")
        self._sandbox_approval.setChecked(s.get("sandbox_require_approval", True))
        form.addRow("Sandbox Guard:", self._sandbox_approval)

        self._auto_ckpt = QCheckBox("Automatically save checkpoints on accepted evolution")
        self._auto_ckpt.setChecked(s.get("auto_checkpoint", True))
        form.addRow("Checkpoints:", self._auto_ckpt)

        root.addLayout(form)

        btn_row = QHBoxLayout()
        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("primary")
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)

        self._saved_lbl = QLabel("")
        self._saved_lbl.setStyleSheet("color: #00D4FF;")
        btn_row.addWidget(self._saved_lbl)
        btn_row.addStretch()
        root.addLayout(btn_row)
        root.addStretch()

    def _save(self):
        self.ctx.save_settings({
            "backend": self._backend.currentText(),
            "n_gpu_layers": self._gpu_layers.value(),
            "n_ctx": self._n_ctx.value(),
            "max_context_tokens": self._max_ctx_tok.value(),
            "max_output_tokens": self._max_out_tok.value(),
            "temperature": self._temp.value(),
            "top_p": self._top_p.value(),
            "vram_limit_gb": self._vram_limit.value(),
            "antigravity_bridge_port": self._bridge_port.value(),
            "sandbox_require_approval": self._sandbox_approval.isChecked(),
            "auto_checkpoint": self._auto_ckpt.isChecked(),
        })
        self._saved_lbl.setText("✓ Settings saved & applied.")
