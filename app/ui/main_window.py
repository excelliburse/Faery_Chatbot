from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.backend.gemma_service import GemmaService
from app.backend.worker import ChatWorker
from app.config import AI_DISPLAY_NAME, AVAILABLE_MODELS, DEFAULT_MODEL, DEFAULT_SYSTEM_PROMPT
from app.ui.widgets import ChatBubble, ChatInputBox


class MainWindow(QMainWindow):
    """Primary GUI window for the Gemma 3 PySide6 chatbot."""

    def __init__(self, service: GemmaService) -> None:
        super().__init__()
        self._service = service
        self._worker: ChatWorker | None = None
        self._active_bot_bubble: ChatBubble | None = None

        self.setWindowTitle("Faery Chatbot")
        self.resize(820, 680)
        self._setup_ui()
        self._start_new_session()

    def _setup_ui(self) -> None:
        self.setStyleSheet("QMainWindow { background-color: #020617; }")

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(14, 12, 14, 14)
        main_layout.setSpacing(10)

        # --- Top Bar ---
        top_bar = QHBoxLayout()
        title_label = QLabel("Faery")
        title_label.setStyleSheet("color: #f8fafc; font-size: 16px; font-weight: bold;")

        self._model_combo = QComboBox()
        available_models = self._service.list_chat_models() or AVAILABLE_MODELS
        self._model_combo.addItems(available_models)
        self._model_combo.setCurrentText(DEFAULT_MODEL)
        self._model_combo.setStyleSheet(
            """
            QComboBox {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 5px 10px;
            }
            """
        )
        self._model_combo.currentTextChanged.connect(lambda _: self._start_new_session())

        self._new_chat_btn = QPushButton("New Chat")
        self._new_chat_btn.setCursor(Qt.PointingHandCursor)
        self._new_chat_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #1e293b;
                color: #e2e8f0;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 14px;
            }
            QPushButton:hover { background-color: #334155; }
            """
        )
        self._new_chat_btn.clicked.connect(self._start_new_session)

        top_bar.addWidget(title_label)
        top_bar.addStretch()
        top_bar.addWidget(self._model_combo)
        top_bar.addWidget(self._new_chat_btn)
        main_layout.addLayout(top_bar)

        # --- Scrollable Message Feed ---
        self._scroll_area = QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setStyleSheet(
            "QScrollArea { background-color: #0f172a; border: 1px solid #1e293b; border-radius: 10px; }"
        )

        self._messages_container = QWidget()
        self._messages_container.setStyleSheet("background-color: transparent;")
        self._messages_layout = QVBoxLayout(self._messages_container)
        self._messages_layout.setContentsMargins(10, 12, 10, 12)
        self._messages_layout.setSpacing(6)
        self._messages_layout.addStretch()

        self._scroll_area.setWidget(self._messages_container)
        main_layout.addWidget(self._scroll_area, stretch=1)

        # --- Bottom Input Area ---
        input_row = QHBoxLayout()
        self._input_box = ChatInputBox()
        self._input_box.submit_requested.connect(self._send_message)

        self._send_btn = QPushButton("Send")
        self._send_btn.setFixedSize(92, 76)
        self._send_btn.setCursor(Qt.PointingHandCursor)
        self._send_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                font-size: 14px;
                font-weight: bold;
                border-radius: 8px;
            }
            QPushButton:hover { background-color: #1d4ed8; }
            QPushButton:disabled { background-color: #334155; color: #94a3b8; }
            """
        )
        self._send_btn.clicked.connect(self._send_message)

        input_row.addWidget(self._input_box, stretch=1)
        input_row.addWidget(self._send_btn)
        main_layout.addLayout(input_row)

    def _clear_messages_ui(self) -> None:
        while self._messages_layout.count() > 1:
            item = self._messages_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _start_new_session(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self._clear_messages_ui()
        model = self._model_combo.currentText()
        self._service.start_new_chat(model_name=model, system_prompt=DEFAULT_SYSTEM_PROMPT)

    def _add_bubble(self, sender: str, text: str, is_user: bool) -> ChatBubble:
        bubble = ChatBubble(sender=sender, text=text, is_user=is_user)
        # Insert right before the trailing stretch spacer
        self._messages_layout.insertWidget(self._messages_layout.count() - 1, bubble)
        self._scroll_to_bottom()
        return bubble

    def _scroll_to_bottom(self) -> None:
        QTimer.singleShot(
            0,
            lambda: self._scroll_area.verticalScrollBar().setValue(
                self._scroll_area.verticalScrollBar().maximum()
            ),
        )

    def _set_busy(self, busy: bool) -> None:
        self._send_btn.setDisabled(busy)
        self._input_box.setDisabled(busy)
        self._model_combo.setDisabled(busy)
        self._new_chat_btn.setDisabled(busy)

    def _send_message(self) -> None:
        prompt = self._input_box.toPlainText().strip()
        if not prompt or (self._worker and self._worker.isRunning()):
            return

        self._input_box.clear()
        self._set_busy(True)

        self._add_bubble("You", prompt, is_user=True)
        self._active_bot_bubble = self._add_bubble(AI_DISPLAY_NAME, "...", is_user=False)
        self._first_chunk = True

        self._worker = ChatWorker(self._service, prompt)
        self._worker.chunk_received.connect(self._on_chunk_received)
        self._worker.finished_response.connect(self._on_response_finished)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.start()

    def _on_chunk_received(self, chunk: str) -> None:
        if self._active_bot_bubble is None:
            return
        if self._first_chunk:
            self._active_bot_bubble.set_text(chunk)
            self._first_chunk = False
        else:
            self._active_bot_bubble.append_text(chunk)
        self._scroll_to_bottom()

    def _on_response_finished(self) -> None:
        self._set_busy(False)
        self._active_bot_bubble = None
        self._input_box.setFocus()

    def _on_error(self, error_message: str) -> None:
        if self._active_bot_bubble is not None:
            self._active_bot_bubble.set_text(f"Error: {error_message}")
        else:
            QMessageBox.critical(self, "API Error", error_message)
        self._set_busy(False)
        self._active_bot_bubble = None

    def closeEvent(self, event) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.requestInterruption()
            self._worker.wait(2000)
        super().closeEvent(event)