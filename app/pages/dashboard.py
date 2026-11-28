"""
PROJECT NEXUS — Page 1: Dashboard
Live system telemetry, model status, evolution summary, and quick actions.
"""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QFrame, QProgressBar, QPushButton,
)
from PySide6.QtCore import Qt, QTimer
from core.nexus_context import get_nexus_context


class MetricCard(QFrame):
    """Dark laboratory telemetry card."""

    def __init__(self, title: str, value: str = "—", subtitle: str = "", accent: str = "#7B4FFF"):
        super().__init__()
        self.setStyleSheet(f"""
            QFrame {{
                background-color: #131325;
                border: 1px solid #222244;
                border-top: 2px solid {accent};
                border-radius: 8px;
                padding: 12px;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setSpacing(6)

        self._title = QLabel(title.upper())
        self._title.setStyleSheet("color: #8080B0; font-size: 11px; font-weight: 600; border: none;")
        layout.addWidget(self._title)

        self._value = QLabel(value)
        self._value.setStyleSheet("color: #FFFFFF; font-size: 22px; font-weight: 700; border: none;")
        layout.addWidget(self._value)

        self._sub = QLabel(subtitle)
        self._sub.setStyleSheet("color: #606090; font-size: 11px; border: none;")
        layout.addWidget(self._sub)

        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setValue(0)
        self._bar.setVisible(False)
        layout.addWidget(self._bar)

    def set_data(self, value: str, subtitle: str = "", progress: int | None = None):
        self._value.setText(value)
        self._sub.setText(subtitle)
        if progress is not None:
            self._bar.setVisible(True)
            self._bar.setValue(max(0, min(100, progress)))


class DashboardPage(QWidget):
    def __init__(self):
        super().__init__()
        self.ctx = get_nexus_context()
        self._build_ui()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(2000)
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        # Header
        hdr = QHBoxLayout()
        title = QLabel("PROJECT NEXUS — System Dashboard")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        hdr.addWidget(title)
        hdr.addStretch()

        refresh_btn = QPushButton("↻ Refresh")
        refresh_btn.clicked.connect(self.refresh)
        hdr.addWidget(refresh_btn)
        root.addLayout(hdr)

        # Grid of KPI cards
        grid = QGridLayout()
        grid.setSpacing(12)

        self.card_model = MetricCard("Active AI Model", "Not Loaded", "Select a model in Models", "#7B4FFF")
        self.card_cpu = MetricCard("CPU Utilization", "—%", "Intel Core i7-13650HX", "#00D4FF")
        self.card_gpu = MetricCard("GPU Utilization", "—%", "NVIDIA RTX 5060 Laptop", "#00D4FF")
        self.card_ram = MetricCard("System RAM", "— GB", "—", "#7B4FFF")
        self.card_vram = MetricCard("Dedicated VRAM", "— GB", "—", "#00D4FF")
        self.card_tps = MetricCard("Inference Speed", "0.0 tok/s", "Context: 0%", "#7B4FFF")
        self.card_exp = MetricCard("Total Experiments", "0", "0 accepted / 0 rejected", "#00D4FF")
        self.card_ckpt = MetricCard("Best Checkpoint", "None", "Run benchmark to establish", "#7B4FFF")

        cards = [
            self.card_model, self.card_cpu, self.card_gpu, self.card_ram,
            self.card_vram, self.card_tps, self.card_exp, self.card_ckpt,
        ]
        for idx, card in enumerate(cards):
            grid.addWidget(card, idx // 4, idx % 4)

        root.addLayout(grid)

        # Hardware & Antigravity Bridge info panel
        info_frame = QFrame()
        info_frame.setStyleSheet("""
            QFrame {
                background-color: #131325;
                border: 1px solid #222244;
                border-radius: 8px;
                padding: 16px;
            }
        """)
        info_layout = QVBoxLayout(info_frame)
        info_title = QLabel("LABORATORY & ANTIGRAVITY COLLABORATION STATUS")
        info_title.setStyleSheet("color: #00D4FF; font-size: 12px; font-weight: 700; border: none;")
        info_layout.addWidget(info_title)

        self._hw_summary = QLabel("Detecting hardware...")
        self._hw_summary.setWordWrap(True)
        self._hw_summary.setStyleSheet("color: #C0C0E8; font-size: 13px; border: none;")
        info_layout.addWidget(self._hw_summary)

        root.addWidget(info_frame)
        root.addStretch()

    def refresh(self):
        snap = self.ctx.resource_manager.snapshot()
        inf_status = self.ctx.inference_engine.status()
        conv_stats = self.ctx.conversation_manager.get_stats()
        evo_stats = self.ctx.evolution_engine.get_stats()
        best_cp = self.ctx.experiment_tracker.get_best_checkpoint()

        # Model
        model_label = inf_status["model"] if inf_status["loaded"] else "Not Loaded"
        backend_sub = f"Backend: {inf_status['backend']} | Status: {'READY' if inf_status['loaded'] else 'IDLE'}"
        self.card_model.set_data(model_label[:26], backend_sub)

        # CPU / GPU / RAM / VRAM
        self.card_cpu.set_data(f"{snap.cpu_percent:.0f}%", "Logical threads active", int(snap.cpu_percent))
        self.card_gpu.set_data(
            f"{snap.gpu_util_percent:.0f}%",
            snap.gpu_name or "CUDA GPU",
            int(snap.gpu_util_percent),
        )
        self.card_ram.set_data(
            f"{snap.ram_used_gb:.1f} / {snap.ram_total_gb:.1f} GB",
            f"Available: {snap.ram_available_gb:.1f} GB ({snap.ram_percent:.0f}%)",
            int(snap.ram_percent),
        )
        if snap.vram_total_gb > 0:
            self.card_vram.set_data(
                f"{snap.vram_used_gb:.1f} / {snap.vram_total_gb:.1f} GB",
                f"Free: {snap.vram_free_gb:.1f} GB",
                int(snap.vram_percent),
            )
        else:
            self.card_vram.set_data("N/A", "No CUDA VRAM detected")

        # Speed & Context
        self.card_tps.set_data(
            f"{inf_status['tokens_per_second']:.1f} tok/s",
            f"Context: {conv_stats['context_utilization']}% | Gen: {inf_status['total_tokens_generated']} tok",
        )

        # Evolution
        self.card_exp.set_data(
            str(evo_stats["total_experiments"]),
            f"{evo_stats['accepted']} accepted / {evo_stats['rejected']} rejected (Stage: {evo_stats['current_stage']})",
        )

        # Best Checkpoint
        if best_cp:
            self.card_ckpt.set_data(
                best_cp.name[:22],
                f"Score: {best_cp.benchmark_score*100:.1f}% ({best_cp.model_type})",
            )
        else:
            self.card_ckpt.set_data("None", "Run Benchmark to record baseline")

        # Hardware & Memory summary
        mem_stats = self.ctx.memory_manager.stats()
        err_stats = self.ctx.diagnosis_engine.get_error_summary()
        self._hw_summary.setText(
            f"• Storage: D:\\PROJECT_NEXUS | Installed GGUFs: {len(self.ctx.model_manager.installed_models())}\n"
            f"• Memory Entries: {mem_stats['total']} | Diagnosed Errors: {err_stats['total_errors']}\n"
            f"• Bridge Server: Ready via `python launcher.py --bridge` on port {self.ctx.settings.get('antigravity_bridge_port', 8765)}"
        )
