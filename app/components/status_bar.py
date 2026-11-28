"""
PROJECT NEXUS — Status Bar
Shows live resource metrics at the bottom of the window.
"""
from __future__ import annotations
from PySide6.QtWidgets import QStatusBar, QLabel, QWidget, QHBoxLayout
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from core.resource_manager import ResourceSnapshot


class NexusStatusBar(QStatusBar):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            QStatusBar {
                background-color: #080815;
                border-top: 1px solid #1A1A32;
                color: #6060A0;
                font-size: 11px;
            }
        """)

        self._model_lbl   = self._make_label("Model: —")
        self._cpu_lbl     = self._make_label("CPU: —")
        self._ram_lbl     = self._make_label("RAM: —")
        self._vram_lbl    = self._make_label("VRAM: —")
        self._tps_lbl     = self._make_label("Tok/s: —")
        self._backend_lbl = self._make_label("Backend: —")

        self.addPermanentWidget(self._model_lbl)
        self.addPermanentWidget(self._sep())
        self.addPermanentWidget(self._cpu_lbl)
        self.addPermanentWidget(self._ram_lbl)
        self.addPermanentWidget(self._vram_lbl)
        self.addPermanentWidget(self._sep())
        self.addPermanentWidget(self._tps_lbl)
        self.addPermanentWidget(self._backend_lbl)

    def _make_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("color: #6060A0; padding: 0 8px;")
        return lbl

    def _sep(self) -> QLabel:
        sep = QLabel("|")
        sep.setStyleSheet("color: #1A1A32; padding: 0 2px;")
        return sep

    def update_resources(self, snap: ResourceSnapshot):
        self._cpu_lbl.setText(f"CPU: {snap.cpu_percent:.0f}%")
        self._ram_lbl.setText(f"RAM: {snap.ram_used_gb:.1f}/{snap.ram_total_gb:.1f}GB")
        if snap.vram_total_gb > 0:
            self._vram_lbl.setText(f"VRAM: {snap.vram_used_gb:.1f}/{snap.vram_total_gb:.1f}GB")
        # Color code VRAM usage
        vram_pct = snap.vram_percent
        if vram_pct > 85:
            color = "#FF4444"
        elif vram_pct > 65:
            color = "#FFAA00"
        else:
            color = "#00D4FF"
        self._vram_lbl.setStyleSheet(f"color: {color}; padding: 0 8px;")

    def set_model(self, model_name: str, backend: str):
        self._model_lbl.setText(f"◈ {model_name[:30]}")
        self._backend_lbl.setText(f"[{backend}]")

    def set_tps(self, tps: float):
        self._tps_lbl.setText(f"Tok/s: {tps:.1f}")
