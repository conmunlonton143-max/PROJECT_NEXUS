"""
PROJECT NEXUS — Page 8: Memory Center
Search, inspect, add, and manage persistent multi-tier memories.
"""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QTableWidget, QTableWidgetItem, QHeaderView,
)
from core.nexus_context import get_nexus_context
from memory.memory_manager import MemoryType


class MemoryCenterPage(QWidget):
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
        title = QLabel("Memory Center")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        hdr.addWidget(title)
        hdr.addStretch()

        self._stats_lbl = QLabel("Total: 0")
        self._stats_lbl.setStyleSheet("color: #00D4FF; font-size: 12px;")
        hdr.addWidget(self._stats_lbl)
        root.addLayout(hdr)

        # Search & filter bar
        bar = QHBoxLayout()
        self._search_box = QLineEdit()
        self._search_box.setPlaceholderText("Search memories...")
        self._search_box.returnPressed.connect(self.refresh)
        bar.addWidget(self._search_box, stretch=1)

        self._type_combo = QComboBox()
        self._type_combo.addItem("all")
        for mt in MemoryType:
            self._type_combo.addItem(mt.value)
        self._type_combo.currentTextChanged.connect(self.refresh)
        bar.addWidget(self._type_combo)

        search_btn = QPushButton("Search")
        search_btn.setObjectName("primary")
        search_btn.clicked.connect(self.refresh)
        bar.addWidget(search_btn)

        clear_stm_btn = QPushButton("Clear Short-Term")
        clear_stm_btn.clicked.connect(self._clear_stm)
        bar.addWidget(clear_stm_btn)
        root.addLayout(bar)

        # Add memory bar
        add_bar = QHBoxLayout()
        self._add_key = QLineEdit()
        self._add_key.setPlaceholderText("Key (optional)")
        self._add_key.setMaximumWidth(180)
        add_bar.addWidget(self._add_key)

        self._add_content = QLineEdit()
        self._add_content.setPlaceholderText("Store a new long-term memory fact or procedure...")
        add_bar.addWidget(self._add_content, stretch=1)

        add_btn = QPushButton("+ Store Memory")
        add_btn.clicked.connect(self._add_memory)
        add_bar.addWidget(add_btn)
        root.addLayout(add_bar)

        # Table
        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(["ID", "Type", "Key", "Content", "Importance"])
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        root.addWidget(self._table, stretch=1)

    def refresh(self):
        stats = self.ctx.memory_manager.stats()
        self._stats_lbl.setText(f"Total: {stats['total']} | {stats['by_type']}")

        q = self._search_box.text().strip()
        mtype = self._type_combo.currentText()
        type_filter = None if mtype == "all" else mtype

        if q:
            entries = self.ctx.memory_manager.search(q, memory_type=type_filter, limit=100)
        elif type_filter:
            entries = self.ctx.memory_manager.get_by_type(type_filter, limit=100)
        else:
            entries = self.ctx.memory_manager.get_recent(limit=100)

        self._table.setRowCount(len(entries))
        for r, e in enumerate(entries):
            self._table.setItem(r, 0, QTableWidgetItem(e.id))
            self._table.setItem(r, 1, QTableWidgetItem(e.type))
            self._table.setItem(r, 2, QTableWidgetItem(e.key))
            self._table.setItem(r, 3, QTableWidgetItem(e.content[:200]))
            self._table.setItem(r, 4, QTableWidgetItem(f"{e.importance:.2f}"))

    def _add_memory(self):
        content = self._add_content.text().strip()
        if not content:
            return
        key = self._add_key.text().strip()
        self.ctx.memory_manager.store(content, MemoryType.LONG_TERM, key=key, importance=0.8)
        self._add_content.clear()
        self._add_key.clear()
        self.refresh()

    def _clear_stm(self):
        self.ctx.memory_manager.clear_short_term()
        self.refresh()
