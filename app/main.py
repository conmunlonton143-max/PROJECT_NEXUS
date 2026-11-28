"""
PROJECT NEXUS — Main Application Window
Professional dark UI with violet/cyan accents. PySide6.
"""
from __future__ import annotations
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout,
    QVBoxLayout, QStackedWidget, QLabel, QPushButton,
    QSizePolicy, QFrame,
)
from PySide6.QtCore import Qt, QTimer, QThread, Signal, QSize
from PySide6.QtGui import QFont, QIcon, QColor, QPalette, QFontDatabase

from app.pages.dashboard import DashboardPage
from app.pages.chat import ChatPage
from app.pages.model_manager import ModelManagerPage
from app.pages.evolution import EvolutionPage
from app.pages.weight_lab import WeightLabPage
from app.pages.code_lab import CodeLabPage
from app.pages.benchmark_page import BenchmarkPage
from app.pages.memory_center import MemoryCenterPage
from app.pages.settings_page import SettingsPage
from app.components.nav_sidebar import NavSidebar
from app.components.status_bar import NexusStatusBar
from core.resource_manager import get_resource_manager


# ─────────────────────────── STYLE SHEET ────────────────────────────────────

NEXUS_STYLESHEET = """
/* ── Global ─────────────────────────────────────────────── */
* {
    font-family: "Segoe UI", "Inter", sans-serif;
    color: #E0E0F0;
}
QMainWindow, QWidget {
    background-color: #0D0D1A;
}
QScrollBar:vertical {
    background: #131325;
    width: 8px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #3A3A6A;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: #7B4FFF; }
QScrollBar:horizontal {
    background: #131325;
    height: 8px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal {
    background: #3A3A6A;
    border-radius: 4px;
    min-width: 30px;
}

/* ── Buttons ─────────────────────────────────────────────── */
QPushButton {
    background-color: #1E1E3A;
    color: #C0C0E8;
    border: 1px solid #2A2A5A;
    border-radius: 6px;
    padding: 7px 16px;
    font-size: 13px;
}
QPushButton:hover {
    background-color: #2A2A55;
    border-color: #7B4FFF;
    color: #FFFFFF;
}
QPushButton:pressed { background-color: #7B4FFF; color: #FFFFFF; }
QPushButton#primary {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #7B4FFF, stop:1 #00D4FF);
    color: #FFFFFF;
    border: none;
    font-weight: 600;
}
QPushButton#primary:hover { opacity: 0.9; }
QPushButton#danger {
    background-color: #3A1A1A;
    border-color: #FF4444;
    color: #FF8080;
}
QPushButton#danger:hover { background-color: #FF4444; color: #FFFFFF; }

/* ── Inputs ──────────────────────────────────────────────── */
QLineEdit, QTextEdit, QPlainTextEdit {
    background-color: #131325;
    border: 1px solid #2A2A5A;
    border-radius: 6px;
    padding: 6px 10px;
    color: #E0E0F0;
    selection-background-color: #7B4FFF;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border-color: #7B4FFF;
}
QComboBox {
    background-color: #131325;
    border: 1px solid #2A2A5A;
    border-radius: 6px;
    padding: 5px 10px;
    color: #E0E0F0;
}
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView {
    background-color: #1A1A32;
    border: 1px solid #3A3A6A;
    selection-background-color: #7B4FFF;
}
QSpinBox, QDoubleSpinBox {
    background-color: #131325;
    border: 1px solid #2A2A5A;
    border-radius: 6px;
    padding: 5px;
    color: #E0E0F0;
}

/* ── Tables / Lists ──────────────────────────────────────── */
QTableWidget, QListWidget, QTreeWidget {
    background-color: #0F0F20;
    border: 1px solid #1E1E3A;
    border-radius: 6px;
    gridline-color: #1A1A35;
    alternate-background-color: #111122;
}
QHeaderView::section {
    background-color: #1A1A32;
    color: #9090C0;
    border: none;
    padding: 6px;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 1px;
}
QTableWidget::item:selected, QListWidget::item:selected {
    background-color: #2A2A55;
    color: #FFFFFF;
}
QTableWidget::item:hover, QListWidget::item:hover {
    background-color: #1E1E3A;
}

/* ── Progress Bar ────────────────────────────────────────── */
QProgressBar {
    background-color: #1A1A32;
    border: none;
    border-radius: 4px;
    height: 8px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #7B4FFF, stop:1 #00D4FF);
    border-radius: 4px;
}

/* ── Tabs ────────────────────────────────────────────────── */
QTabBar::tab {
    background: #131325;
    border: 1px solid #1E1E3A;
    padding: 7px 16px;
    border-radius: 4px 4px 0 0;
    color: #8080B0;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: #1E1E3A;
    color: #FFFFFF;
    border-bottom-color: #7B4FFF;
}
QTabWidget::pane { border: 1px solid #1E1E3A; }

/* ── Separators ──────────────────────────────────────────── */
QFrame[frameShape="4"], QFrame[frameShape="5"] {
    color: #1E1E3A;
}

/* ── Tooltips ────────────────────────────────────────────── */
QToolTip {
    background-color: #1A1A32;
    color: #E0E0F0;
    border: 1px solid #3A3A6A;
    border-radius: 4px;
    padding: 4px 8px;
}

/* ── Slider ──────────────────────────────────────────────── */
QSlider::groove:horizontal {
    background: #1A1A32;
    height: 6px;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #7B4FFF;
    width: 14px;
    height: 14px;
    border-radius: 7px;
    margin: -4px 0;
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #7B4FFF, stop:1 #00D4FF);
    border-radius: 3px;
}
"""


# ─────────────────────────── MAIN WINDOW ────────────────────────────────────

class NexusMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PROJECT NEXUS — Autonomous AI Research Lab")
        self.setMinimumSize(1280, 760)
        self.resize(1440, 900)

        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Build UI
        self._build_sidebar(root_layout)
        self._build_content(root_layout)

        # Status bar
        self._status_bar = NexusStatusBar(self)
        self.setStatusBar(self._status_bar)

        # Resource monitor
        self._resource_mgr = get_resource_manager()
        self._resource_mgr.register_callback(self._on_resource_update)
        self._resource_mgr.start()

        # Navigate to dashboard
        self._navigate(0)

    def _build_sidebar(self, layout: QHBoxLayout):
        self._sidebar = NavSidebar()
        self._sidebar.page_selected.connect(self._navigate)
        layout.addWidget(self._sidebar)

    def _build_content(self, layout: QHBoxLayout):
        content_frame = QWidget()
        content_frame.setObjectName("content_frame")
        content_layout = QVBoxLayout(content_frame)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # Page stack
        self._stack = QStackedWidget()
        self._pages = [
            DashboardPage(),
            ChatPage(),
            ModelManagerPage(),
            EvolutionPage(),
            WeightLabPage(),
            CodeLabPage(),
            BenchmarkPage(),
            MemoryCenterPage(),
            SettingsPage(),
        ]
        for page in self._pages:
            self._stack.addWidget(page)

        content_layout.addWidget(self._stack)
        layout.addWidget(content_frame, stretch=1)

    def _navigate(self, index: int):
        self._stack.setCurrentIndex(index)
        self._sidebar.set_active(index)

    def _on_resource_update(self, snapshot):
        self._status_bar.update_resources(snapshot)

    def closeEvent(self, event):
        self._resource_mgr.stop()
        super().closeEvent(event)


# ─────────────────────────── ENTRY POINT ────────────────────────────────────

def launch():
    app = QApplication(sys.argv)
    app.setApplicationName("PROJECT NEXUS")
    app.setApplicationVersion("1.0.0")
    app.setStyleSheet(NEXUS_STYLESHEET)

    # Set dark palette as base
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#0D0D1A"))
    palette.setColor(QPalette.WindowText, QColor("#E0E0F0"))
    palette.setColor(QPalette.Base, QColor("#131325"))
    palette.setColor(QPalette.AlternateBase, QColor("#111122"))
    palette.setColor(QPalette.Text, QColor("#E0E0F0"))
    palette.setColor(QPalette.Button, QColor("#1E1E3A"))
    palette.setColor(QPalette.ButtonText, QColor("#E0E0F0"))
    palette.setColor(QPalette.Highlight, QColor("#7B4FFF"))
    palette.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    app.setPalette(palette)

    win = NexusMainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    launch()
