"""
PROJECT NEXUS — Page 3: Model Manager
Browse catalog, download GGUF models, verify, load/unload, and delete.
"""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QProgressBar, QMessageBox,
    QHeaderView, QFileDialog,
)
from PySide6.QtCore import Qt, QThread, Signal
from core.nexus_context import get_nexus_context


class DownloadWorker(QThread):
    progress = Signal(str, float)
    done = Signal(bool, str)

    def __init__(self, ctx, model_id: str):
        super().__init__()
        self.ctx = ctx
        self.model_id = model_id

    def run(self):
        ok = self.ctx.model_manager.download_model(
            self.model_id,
            progress_callback=lambda msg, pct: self.progress.emit(msg, pct),
        )
        self.done.emit(ok, self.model_id)


class LoadWorker(QThread):
    status = Signal(str)
    done = Signal(bool)

    def __init__(self, ctx, model_path: str):
        super().__init__()
        self.ctx = ctx
        self.model_path = model_path

    def run(self):
        ok = self.ctx.inference_engine.load_model(
            self.model_path,
            progress_callback=lambda msg: self.status.emit(msg),
        )
        self.done.emit(ok)


class ModelManagerPage(QWidget):
    def __init__(self):
        super().__init__()
        self.ctx = get_nexus_context()
        self._dl_worker = None
        self._load_worker = None
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        title = QLabel("Model Manager")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        hdr.addWidget(title)
        hdr.addStretch()

        browse_btn = QPushButton("Load Local File...")
        browse_btn.clicked.connect(self._load_local_file)
        hdr.addWidget(browse_btn)

        unload_btn = QPushButton("Unload Current")
        unload_btn.clicked.connect(self._unload_model)
        hdr.addWidget(unload_btn)

        refresh_btn = QPushButton("↻ Refresh")
        refresh_btn.clicked.connect(self.refresh)
        hdr.addWidget(refresh_btn)
        root.addLayout(hdr)

        # Status + Progress
        self._status_lbl = QLabel("Ready.")
        self._status_lbl.setStyleSheet("color: #00D4FF; font-size: 12px;")
        root.addWidget(self._status_lbl)

        self._prog = QProgressBar()
        self._prog.setRange(0, 100)
        self._prog.setVisible(False)
        root.addWidget(self._prog)

        # Catalog table
        cat_lbl = QLabel("COMPATIBLE MODEL CATALOG (8GB VRAM SAFE)")
        cat_lbl.setStyleSheet("color: #8080B0; font-size: 11px; font-weight: 700;")
        root.addWidget(cat_lbl)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(["Name", "Type", "Size", "VRAM Est.", "Status", "Action"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        root.addWidget(self._table, stretch=1)

    def refresh(self):
        catalog = self.ctx.model_manager.catalog()
        self._table.setRowCount(len(catalog))
        for row, entry in enumerate(catalog):
            mid = entry["id"]
            installed = self.ctx.model_manager.is_installed(mid)
            self._table.setItem(row, 0, QTableWidgetItem(entry["name"]))
            self._table.setItem(row, 1, QTableWidgetItem(entry["type"]))
            self._table.setItem(row, 2, QTableWidgetItem(f"{entry['size_gb']:.2f} GB"))
            self._table.setItem(row, 3, QTableWidgetItem(f"{entry['vram_gb']:.1f} GB"))
            self._table.setItem(row, 4, QTableWidgetItem("✅ Installed" if installed else "Available"))

            btn_widget = QWidget()
            btn_layout = QHBoxLayout(btn_widget)
            btn_layout.setContentsMargins(4, 2, 4, 2)
            if installed:
                load_btn = QPushButton("Load")
                load_btn.setObjectName("primary")
                load_btn.clicked.connect(lambda _, m=mid: self._load_catalog_model(m))
                btn_layout.addWidget(load_btn)

                del_btn = QPushButton("Delete")
                del_btn.setObjectName("danger")
                del_btn.clicked.connect(lambda _, m=mid: self._delete_model(m))
                btn_layout.addWidget(del_btn)
            else:
                dl_btn = QPushButton("Download")
                dl_btn.clicked.connect(lambda _, m=mid: self._download_model(m))
                btn_layout.addWidget(dl_btn)
            self._table.setCellWidget(row, 5, btn_widget)

    def _download_model(self, model_id: str):
        self._prog.setVisible(True)
        self._prog.setValue(0)
        self._dl_worker = DownloadWorker(self.ctx, model_id)
        self._dl_worker.progress.connect(lambda msg, pct: (
            self._status_lbl.setText(msg),
            self._prog.setValue(int(pct * 100)),
        ))
        self._dl_worker.done.connect(lambda ok, mid: (
            self._prog.setVisible(False),
            self._status_lbl.setText(f"Download {'succeeded' if ok else 'failed'}: {mid}"),
            self.refresh(),
        ))
        self._dl_worker.start()

    def _load_catalog_model(self, model_id: str):
        path = self.ctx.model_manager.get_model_path(model_id)
        if path:
            self._start_load(path)

    def _load_local_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select GGUF Model", str(self.ctx.model_manager.models_dir),
            "GGUF Models (*.gguf);;All Files (*)"
        )
        if path:
            self._start_load(path)

    def _start_load(self, path: str):
        self._status_lbl.setText(f"Loading {path}...")
        self._load_worker = LoadWorker(self.ctx, path)
        self._load_worker.status.connect(self._status_lbl.setText)
        self._load_worker.done.connect(lambda ok: self._status_lbl.setText(
            f"Loaded: {self.ctx.inference_engine.model_name}" if ok else "Model load failed."
        ))
        self._load_worker.start()

    def _unload_model(self):
        self.ctx.inference_engine.unload_model()
        self._status_lbl.setText("Model unloaded from memory.")

    def _delete_model(self, model_id: str):
        reply = QMessageBox.question(
            self, "Confirm Deletion",
            f"Delete model '{model_id}' from disk?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.ctx.model_manager.delete_model(model_id)
            self.refresh()
