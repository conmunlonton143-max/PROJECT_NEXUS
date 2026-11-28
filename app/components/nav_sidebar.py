"""
PROJECT NEXUS — Navigation Sidebar
"""
from __future__ import annotations
from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel, QSizePolicy
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont


NAV_ITEMS = [
    ("⬡", "Dashboard"),
    ("◈", "AI Chat"),
    ("⊞", "Models"),
    ("⬢", "Evolution"),
    ("⬡", "Weight Lab"),
    ("◉", "Code Lab"),
    ("▦", "Benchmark"),
    ("◎", "Memory"),
    ("⚙", "Settings"),
]

NAV_STYLE = """
QWidget#sidebar {
    background-color: #080815;
    border-right: 1px solid #1A1A32;
    min-width: 70px;
    max-width: 70px;
}
QPushButton#nav_btn {
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 10px 4px;
    color: #505080;
    font-size: 10px;
    text-align: center;
}
QPushButton#nav_btn:hover {
    background-color: #1A1A32;
    color: #A080FF;
}
QPushButton#nav_btn[active="true"] {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #2A1A5A, stop:1 #0D2040);
    color: #9B6FFF;
    border-left: 2px solid #7B4FFF;
}
"""


class NavButton(QPushButton):
    def __init__(self, icon: str, label: str, index: int):
        super().__init__()
        self.setObjectName("nav_btn")
        self._index = index
        self.setText(f"{icon}\n{label}")
        self.setProperty("active", False)
        font = QFont("Segoe UI", 9)
        self.setFont(font)
        self.setFixedHeight(64)
        self.setFixedWidth(70)
        self.setCursor(Qt.PointingHandCursor)

    @property
    def index(self):
        return self._index

    def set_active(self, active: bool):
        self.setProperty("active", active)
        self.style().unpolish(self)
        self.style().polish(self)


class NavSidebar(QWidget):
    page_selected = Signal(int)

    def __init__(self):
        super().__init__()
        self.setObjectName("sidebar")
        self.setStyleSheet(NAV_STYLE)
        self._buttons: list[NavButton] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        # Logo
        logo = QLabel("N")
        logo.setAlignment(Qt.AlignCenter)
        logo.setFixedHeight(60)
        logo.setStyleSheet("""
            font-size: 28px;
            font-weight: 900;
            color: #7B4FFF;
            background: transparent;
            padding-top: 10px;
        """)
        layout.addWidget(logo)

        # Nav buttons
        for i, (icon, label) in enumerate(NAV_ITEMS):
            btn = NavButton(icon, label, i)
            btn.clicked.connect(lambda checked, idx=i: self.page_selected.emit(idx))
            self._buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch()

    def set_active(self, index: int):
        for btn in self._buttons:
            btn.set_active(btn.index == index)
