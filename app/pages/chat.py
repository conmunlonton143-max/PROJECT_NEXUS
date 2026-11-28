"""
PROJECT NEXUS — Page 2: AI Chat
Streaming local AI chat with token metrics, stop button, copy, and generation settings.
"""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QPlainTextEdit, QComboBox, QDoubleSpinBox, QSpinBox,
    QApplication, QFrame, QCheckBox,
)
from PySide6.QtCore import Qt, QThread, Signal
from core.nexus_context import get_nexus_context


class ChatWorker(QThread):
    token_received = Signal(str)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, ctx, prompt: str, temperature: float, max_tokens: int):
        super().__init__()
        self.ctx = ctx
        self.prompt = prompt
        self.temperature = temperature
        self.max_tokens = max_tokens

    def run(self):
        try:
            parts = []
            for tok in self.ctx.conversation_manager.chat_stream(
                self.prompt,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            ):
                parts.append(tok)
                self.token_received.emit(tok)
            self.finished_ok.emit("".join(parts))
        except Exception as e:
            self.failed.emit(str(e))


class ChatPage(QWidget):
    def __init__(self):
        super().__init__()
        self.ctx = get_nexus_context()
        self._worker: ChatWorker | None = None
        self._last_response = ""
        if not self.ctx.conversation_manager.active_id:
            self.ctx.conversation_manager.new_conversation("default")
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        # Top toolbar
        top = QHBoxLayout()
        title = QLabel("AI Chat — Local Inference")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        top.addWidget(title)
        top.addStretch()

        self._model_lbl = QLabel("Model: Not Loaded")
        self._model_lbl.setStyleSheet("color: #00D4FF; font-size: 12px;")
        top.addWidget(self._model_lbl)

        new_btn = QPushButton("+ New Chat")
        new_btn.clicked.connect(self._new_chat)
        top.addWidget(new_btn)

        copy_btn = QPushButton("Copy Last")
        copy_btn.clicked.connect(self._copy_last)
        top.addWidget(copy_btn)
        root.addLayout(top)

        # Settings bar
        cfg_bar = QHBoxLayout()
        cfg_bar.addWidget(QLabel("Temp:"))
        self._temp_spin = QDoubleSpinBox()
        self._temp_spin.setRange(0.0, 2.0)
        self._temp_spin.setSingleStep(0.1)
        self._temp_spin.setValue(self.ctx.inference_engine.config.temperature)
        cfg_bar.addWidget(self._temp_spin)

        cfg_bar.addWidget(QLabel("Max Tokens:"))
        self._max_tok_spin = QSpinBox()
        self._max_tok_spin.setRange(64, 8192)
        self._max_tok_spin.setSingleStep(128)
        self._max_tok_spin.setValue(self.ctx.inference_engine.config.max_tokens)
        cfg_bar.addWidget(self._max_tok_spin)

        self._web_chk = QCheckBox("🌐 Tra mạng")
        self._web_chk.setToolTip("Tìm kiếm DuckDuckGo trước khi trả lời")
        cfg_bar.addWidget(self._web_chk)

        self._stats_lbl = QLabel("In: 0 | Out: 0 | Tok/s: 0.0 | Ctx: 0%")
        self._stats_lbl.setStyleSheet("color: #8080B0; font-size: 12px;")
        cfg_bar.addStretch()
        cfg_bar.addWidget(self._stats_lbl)
        root.addLayout(cfg_bar)

        # Chat transcript
        self._chat_view = QTextEdit()
        self._chat_view.setReadOnly(True)
        self._chat_view.setStyleSheet("""
            QTextEdit {
                background-color: #0F0F20;
                border: 1px solid #222244;
                border-radius: 8px;
                padding: 12px;
                font-size: 13px;
                line-height: 1.5;
            }
        """)
        root.addWidget(self._chat_view, stretch=1)

        # Input area
        input_row = QHBoxLayout()
        self._input_box = QPlainTextEdit()
        self._input_box.setPlaceholderText("Ask NEXUS anything... (Enter to send, Shift+Enter for newline)")
        self._input_box.setFixedHeight(80)
        input_row.addWidget(self._input_box, stretch=1)

        btn_col = QVBoxLayout()
        self._send_btn = QPushButton("Send ▶")
        self._send_btn.setObjectName("primary")
        self._send_btn.clicked.connect(self._send_message)
        btn_col.addWidget(self._send_btn)

        self._stop_btn = QPushButton("■ Stop")
        self._stop_btn.setObjectName("danger")
        self._stop_btn.setEnabled(False)
        self._stop_btn.clicked.connect(self._stop_generation)
        btn_col.addWidget(self._stop_btn)
        input_row.addLayout(btn_col)
        root.addLayout(input_row)

    def showEvent(self, event):
        super().showEvent(event)
        status = self.ctx.inference_engine.status()
        self._model_lbl.setText(
            f"Model: {status['model']} [{status['backend']}]" if status["loaded"] else "Model: Not Loaded (go to Models)"
        )

    def _new_chat(self):
        self.ctx.conversation_manager.new_conversation()
        self._chat_view.clear()
        self._last_response = ""

    def _copy_last(self):
        if self._last_response:
            QApplication.clipboard().setText(self._last_response)

    def _send_message(self):
        text = self._input_box.toPlainText().strip()
        if not text or (self._worker and self._worker.isRunning()):
            return
        if not self.ctx.inference_engine.is_loaded:
            self._chat_view.append("<b style='color:#FF6060;'>[System]</b> No model loaded. Please load a model in the <b>Models</b> page first.\n")
            return

        self._input_box.clear()
        self._chat_view.append(f"<b style='color:#00D4FF;'>You:</b> {text}\n")
        self._chat_view.append("<b style='color:#9B6FFF;'>NEXUS:</b> ")

        self._send_btn.setEnabled(False)
        self._stop_btn.setEnabled(True)

        prompt_to_send = text
        if self._web_chk.isChecked():
            from core.web_search import WebSearchEngine
            web_ctx = WebSearchEngine().format_context(text, max_results=3)
            prompt_to_send = f"{web_ctx}\n\nDựa trên kết quả tra mạng trên (kèm nguồn), hãy trả lời: {text}"

        self._worker = ChatWorker(
            self.ctx,
            prompt_to_send,
            self._temp_spin.value(),
            self._max_tok_spin.value(),
        )
        self._worker.token_received.connect(self._on_token)
        self._worker.finished_ok.connect(self._on_done)
        self._worker.failed.connect(self._on_error)
        self._worker.start()

    def _on_token(self, tok: str):
        cursor = self._chat_view.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(tok)
        self._chat_view.setTextCursor(cursor)
        self._chat_view.ensureCursorVisible()

    def _on_done(self, full_text: str):
        self._last_response = full_text
        self._chat_view.append("\n")
        self._send_btn.setEnabled(True)
        self._stop_btn.setEnabled(False)
        s = self.ctx.conversation_manager.get_stats()
        self._stats_lbl.setText(
            f"In: {s['input_tokens']} | Out: {s['output_tokens']} | "
            f"Tok/s: {s['tokens_per_second']} | Ctx: {s['context_utilization']}%"
        )

    def _on_error(self, err: str):
        self._chat_view.append(f"\n<b style='color:#FF4444;'>[Error]</b> {err}\n")
        self._send_btn.setEnabled(True)
        self._stop_btn.setEnabled(False)

    def _stop_generation(self):
        self.ctx.conversation_manager.stop()
        self._stop_btn.setEnabled(False)
