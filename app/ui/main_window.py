from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.backend.gemma_service import GemmaService
from app.backend.storage import ChatStorage
from app.backend.worker import ChatWorker, StartupTitleSyncWorker, TitleWorker
from app.config import AI_DISPLAY_NAME, AVAILABLE_MODELS, DEFAULT_SYSTEM_PROMPT
from app.ui.widgets import ChatBubble, ChatInputBox
from app.ui.assets import load_logo_pixmap


class MainWindow(QMainWindow):
    """Primary GUI window with persistent multi-session chat history."""

    def __init__(self, service: GemmaService, storage: ChatStorage) -> None:
        super().__init__()
        self._service = service
        self._storage = storage
        self._worker: ChatWorker | None = None
        self._active_bot_bubble: ChatBubble | None = None
        self._current_session_id: str | None = None
        self._first_chunk = True
        self._title_worker: TitleWorker | None = None
        self._startup_title_worker: StartupTitleSyncWorker | None = None

        self.setWindowTitle(f"{AI_DISPLAY_NAME} Desktop Chat")
        self.setWindowIcon(QIcon(load_logo_pixmap(64, AI_DISPLAY_NAME)))
        self.resize(1040, 720)
        self._setup_ui()
        self._load_initial_state()

    def _setup_ui(self) -> None:
        self.setStyleSheet("QMainWindow { background-color: #020617; }")

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(2)
        splitter.setStyleSheet("QSplitter::handle { background-color: #1e293b; }")
        self.setCentralWidget(splitter)

        # --- Left Sidebar (Sessions) ---
        sidebar = QWidget()
        sidebar.setMinimumWidth(220)
        sidebar.setMaximumWidth(320)
        sidebar.setStyleSheet("background-color: #090f1f;")
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(10, 12, 10, 12)
        sidebar_layout.setSpacing(10)

        self._new_chat_btn = QPushButton("+ New Chat")
        self._new_chat_btn.setCursor(Qt.PointingHandCursor)
        self._new_chat_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                font-weight: bold;
                border-radius: 8px;
                padding: 9px 12px;
            }
            QPushButton:hover { background-color: #1d4ed8; }
            QPushButton:disabled { background-color: #334155; color: #94a3b8; }
            """
        )
        self._new_chat_btn.clicked.connect(self._start_new_session)

        history_label = QLabel("Previous Chats")
        history_label.setStyleSheet("color: #94a3b8; font-size: 12px; font-weight: bold;")

        self._session_list = QListWidget()
        self._session_list.setStyleSheet(
            """
            QListWidget {
                background-color: #0f172a;
                color: #e2e8f0;
                border: 1px solid #1e293b;
                border-radius: 8px;
                padding: 4px;
            }
            QListWidget::item {
                padding: 8px 10px;
                border-radius: 6px;
            }
            QListWidget::item:selected {
                background-color: #1e3a8a;
                color: #ffffff;
            }
            QListWidget::item:hover:!selected {
                background-color: #1e293b;
            }
            """
        )
        self._session_list.itemClicked.connect(self._on_session_clicked)
        self._session_list.itemChanged.connect(self._on_session_renamed)

        sidebar_actions = QHBoxLayout()
        self._rename_chat_btn = QPushButton("Rename")
        self._rename_chat_btn.setCursor(Qt.PointingHandCursor)
        self._rename_chat_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #1e293b;
                color: #e2e8f0;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 7px 10px;
            }
            QPushButton:hover { background-color: #334155; }
            QPushButton:disabled { color: #64748b; }
            """
        )
        self._rename_chat_btn.clicked.connect(self._trigger_rename_selected)

        self._delete_chat_btn = QPushButton("Delete")
        self._delete_chat_btn.setCursor(Qt.PointingHandCursor)
        self._delete_chat_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #1e293b;
                color: #fca5a5;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 7px 10px;
            }
            QPushButton:hover { background-color: #7f1d1d; color: #ffffff; }
            QPushButton:disabled { color: #64748b; }
            """
        )
        self._delete_chat_btn.clicked.connect(self._delete_current_session)

        sidebar_actions.addWidget(self._rename_chat_btn)
        sidebar_actions.addWidget(self._delete_chat_btn)

        sidebar_layout.addWidget(self._new_chat_btn)
        sidebar_layout.addWidget(history_label)
        sidebar_layout.addWidget(self._session_list, stretch=1)
        sidebar_layout.addLayout(sidebar_actions)

        # --- Right Chat Panel ---
        chat_panel = QWidget()
        main_layout = QVBoxLayout(chat_panel)
        main_layout.setContentsMargins(14, 12, 14, 14)
        main_layout.setSpacing(10)

        top_bar = QHBoxLayout()

        logo_label = QLabel()
        logo_label.setPixmap(load_logo_pixmap(28, AI_DISPLAY_NAME))
        logo_label.setFixedSize(28, 28)

        title_label = QLabel(f"{AI_DISPLAY_NAME} Chat")
        title_label.setStyleSheet("color: #f8fafc; font-size: 16px; font-weight: bold;")

        self._model_combo = QComboBox()
        available_models = self._service.list_chat_models() or AVAILABLE_MODELS
        self._model_combo.addItems(available_models)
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
        self._model_combo.currentTextChanged.connect(self._on_model_changed)

        top_bar.addWidget(logo_label)
        top_bar.addWidget(title_label)
        top_bar.addStretch()
        top_bar.addWidget(self._model_combo)
        main_layout.addLayout(top_bar)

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

        splitter.addWidget(sidebar)
        splitter.addWidget(chat_panel)
        splitter.setSizes([250, 790])

    def _load_initial_state(self) -> None:
     self._refresh_session_list()
     sessions = self._storage.list_sessions()
     if sessions:
         self._load_session(sessions[0]["id"])
         self._sync_titles_on_startup()
     else:
         self._start_new_session()

    def _refresh_session_list(self) -> None:
     self._session_list.blockSignals(True)
     try:
         self._session_list.clear()
         for session in self._storage.list_sessions():
             item = QListWidgetItem(session["title"])
             item.setData(Qt.UserRole, session["id"])
             item.setFlags(item.flags() | Qt.ItemIsEditable)
             item.setToolTip(
                 f"Double-click to rename\nModel: {session['model']}\nUpdated: {session['updated_at']}"
             )
             self._session_list.addItem(item)
             if session["id"] == self._current_session_id:
                 self._session_list.setCurrentItem(item)
     finally:
         self._session_list.blockSignals(False)

    def _clear_messages_ui(self) -> None:
        while self._messages_layout.count() > 1:
            item = self._messages_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _start_new_session(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self._current_session_id = None
        self._session_list.clearSelection()
        self._clear_messages_ui()
        self._service.start_new_chat(
            model_name=self._model_combo.currentText(),
            system_prompt=DEFAULT_SYSTEM_PROMPT,
        )
        self._input_box.setFocus()

    def _load_session(self, session_id: str) -> None:
        if self._worker and self._worker.isRunning():
            return

        session = self._storage.get_session(session_id)
        if not session:
            return

        self._current_session_id = session_id
        messages = self._storage.get_messages(session_id)

        # Sync model dropdown without triggering a reset
        self._model_combo.blockSignals(True)
        if self._model_combo.findText(session["model"]) != -1:
            self._model_combo.setCurrentText(session["model"])
        self._model_combo.blockSignals(False)

        self._clear_messages_ui()
        for msg in messages:
            is_user = msg["role"] == "user"
            sender = "You" if is_user else AI_DISPLAY_NAME
            self._add_bubble(sender, msg["content"], is_user=is_user)

        self._service.start_new_chat(
            model_name=self._model_combo.currentText(),
            system_prompt=session["system_prompt"],
            saved_messages=messages,
        )
        self._refresh_session_list()
        self._input_box.setFocus()

    def _on_session_clicked(self, item: QListWidgetItem) -> None:
        session_id = item.data(Qt.UserRole)
        if session_id and session_id != self._current_session_id:
            self._load_session(session_id)

    def _on_model_changed(self, new_model: str) -> None:
        if self._current_session_id:
            self._storage.update_session_model(self._current_session_id, new_model)
            session = self._storage.get_session(self._current_session_id)
            messages = self._storage.get_messages(self._current_session_id)
            if session:
                self._service.start_new_chat(
                    model_name=new_model,
                    system_prompt=session["system_prompt"],
                    saved_messages=messages,
                )
        else:
            self._service.start_new_chat(
                model_name=new_model,
                system_prompt=DEFAULT_SYSTEM_PROMPT,
            )

    def _delete_current_session(self) -> None:
        if not self._current_session_id or (self._worker and self._worker.isRunning()):
            return

        reply = QMessageBox.question(
            self,
            "Delete Chat",
            "Delete this conversation permanently?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        self._storage.delete_session(self._current_session_id)
        self._current_session_id = None
        self._refresh_session_list()

        remaining = self._storage.list_sessions()
        if remaining:
            self._load_session(remaining[0]["id"])
        else:
            self._start_new_session()

    def _add_bubble(self, sender: str, text: str, is_user: bool) -> ChatBubble:
        bubble = ChatBubble(sender=sender, text=text, is_user=is_user)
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
        self._rename_chat_btn.setDisabled(busy)
        self._delete_chat_btn.setDisabled(busy)
        self._session_list.setDisabled(busy)

    def _send_message(self) -> None:
        prompt = self._input_box.toPlainText().strip()
        if not prompt or (self._worker and self._worker.isRunning()):
            return

        # Lazily create a session in SQLite when the first message is sent in a New Chat
        if self._current_session_id is None:
            self._current_session_id = self._storage.create_session(
                title=prompt,
                model=self._model_combo.currentText(),
                system_prompt=DEFAULT_SYSTEM_PROMPT,
            )

        self._storage.add_message(self._current_session_id, "user", prompt)
        self._refresh_session_list()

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

    def _trigger_rename_selected(self) -> None:
     item = self._session_list.currentItem()
     if item is not None:
         self._session_list.editItem(item)

    def _on_session_renamed(self, item: QListWidgetItem) -> None:
        session_id = item.data(Qt.UserRole)
        new_title = item.text().strip()
        if not session_id:
            return

        if not new_title:
            # Revert empty input back to the saved title
            session = self._storage.get_session(session_id)
            if session:
                self._session_list.blockSignals(True)
                item.setText(session["title"])
                self._session_list.blockSignals(False)
            return

        self._storage.rename_session(session_id, new_title, is_custom=True)

    def _sync_titles_on_startup(self) -> None:
        """Queues only sessions that have new messages since their last summary title."""
        available_models = {
            self._model_combo.itemText(i) for i in range(self._model_combo.count())
        }
        fallback_model = self._model_combo.currentText()

        to_update: list[tuple[str, str, list[dict]]] = []
        for session in self._storage.list_sessions():
            if session["is_custom_title"]:
                continue
            messages = self._storage.get_messages(session["id"])
            if len(messages) < 2:
                continue
            # Skip if no new messages were added since the title was last generated
            if len(messages) <= session["titled_message_count"]:
                continue

            model_name = (
                session["model"] if session["model"] in available_models else fallback_model
            )
            to_update.append((session["id"], model_name, messages))

        if to_update:
            self._startup_title_worker = StartupTitleSyncWorker(self._service, to_update)
            self._startup_title_worker.title_generated.connect(self._on_title_generated)
            self._startup_title_worker.start()

    def _on_response_finished(self, full_text: str) -> None:
        if self._current_session_id and full_text.strip():
            self._storage.add_message(self._current_session_id, "model", full_text)

            session = self._storage.get_session(self._current_session_id)
            messages = self._storage.get_messages(self._current_session_id)

            if session and not session["is_custom_title"] and len(messages) == 2:
                self._title_worker = TitleWorker(
                    service=self._service,
                    session_id=self._current_session_id,
                    model_name=self._model_combo.currentText(),
                    messages=messages,
                )
                self._title_worker.title_generated.connect(self._on_title_generated)
                self._title_worker.start()

            self._refresh_session_list()

        self._set_busy(False)
        self._active_bot_bubble = None
        self._input_box.setFocus()

    def _on_title_generated(
        self, session_id: str, title: str, message_count: int
    ) -> None:
        session = self._storage.get_session(session_id)
        if not session or session["is_custom_title"]:
            return

        self._storage.rename_session(
            session_id,
            title,
            is_custom=False,
            titled_message_count=message_count,
        )
        self._session_list.blockSignals(True)
        try:
            for index in range(self._session_list.count()):
                item = self._session_list.item(index)
                if item and item.data(Qt.UserRole) == session_id:
                    item.setText(title)
                    break
        finally:
            self._session_list.blockSignals(False)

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
        if self._title_worker and self._title_worker.isRunning():
            self._title_worker.wait(2000)
        if self._startup_title_worker and self._startup_title_worker.isRunning():
            self._startup_title_worker.requestInterruption()
            self._startup_title_worker.wait(2000)
        self._storage.close()
        super().closeEvent(event)