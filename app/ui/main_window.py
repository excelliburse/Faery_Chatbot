from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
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
from app.ui.assets import load_logo_pixmap
from app.ui.sounds import SoundManager
from app.ui.theme import (
    ELECTRIC_VIOLET,
    FONT_FAMILY,
    GLASS_CARD,
    GLASS_DARK,
    NEON_MINT,
    SCROLLBAR_QSS,
    TEXT_MUTED,
    TEXT_PRIMARY,
    CyberFaeryBackdrop,
    apply_glow,
    make_geometric_icon,
)
from app.ui.widgets import ChatBubble, ChatInputBox


class MainWindow(QMainWindow):
    """Futuristic dark-mode PySide6 interface matched to the Fairy logo aesthetic."""

    def __init__(self, service: GemmaService, storage: ChatStorage) -> None:
        super().__init__()
        self._service = service
        self._storage = storage
        self._worker: ChatWorker | None = None
        self._title_worker: TitleWorker | None = None
        self._startup_title_worker: StartupTitleSyncWorker | None = None
        self._active_bot_bubble: ChatBubble | None = None
        self._current_session_id: str | None = None
        self._first_chunk = True
        self._sounds = SoundManager(self)

        self.setWindowTitle(f"{AI_DISPLAY_NAME} — AI Assistant")
        self.setWindowIcon(QIcon(load_logo_pixmap(64, AI_DISPLAY_NAME)))
        self.resize(1100, 740)
        self._setup_ui()
        self._load_initial_state()

    def _setup_ui(self) -> None:
        backdrop = CyberFaeryBackdrop()
        self.setCentralWidget(backdrop)

        root_layout = QHBoxLayout(backdrop)
        root_layout.setContentsMargins(14, 14, 14, 14)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(10)
        splitter.setStyleSheet(
            "QSplitter { background: transparent; } "
            "QSplitter::handle { background: transparent; }"
        )
        root_layout.addWidget(splitter)

        # --- Left Glassmorphic Sidebar ---
        sidebar = QFrame()
        sidebar.setMinimumWidth(240)
        sidebar.setMaximumWidth(320)
        sidebar.setStyleSheet(
            f"""
            QFrame#sidebarCard {{
                background-color: {GLASS_DARK};
                border: 1px solid rgba(157, 78, 221, 70);
                border-radius: 18px;
            }}
            """
        )
        sidebar.setObjectName("sidebarCard")

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(14, 16, 14, 14)
        sidebar_layout.setSpacing(12)

        # Top-corner glowing geometric fairy logo + Brand title
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)

        logo_label = QLabel()
        logo_label.setPixmap(load_logo_pixmap(38, AI_DISPLAY_NAME))
        logo_label.setFixedSize(38, 38)
        logo_label.setStyleSheet("background: transparent; border: none;")
        apply_glow(logo_label, NEON_MINT, blur=20)

        brand_text_col = QVBoxLayout()
        brand_text_col.setSpacing(1)
        brand_name = QLabel(AI_DISPLAY_NAME)
        brand_name.setStyleSheet(
            f"font-family: {FONT_FAMILY}; font-size: 16px; font-weight: 700; "
            f"color: {TEXT_PRIMARY}; background: transparent; border: none;"
        )
        brand_sub = QLabel("NEURAL ASSISTANT")
        brand_sub.setStyleSheet(
            f"font-family: {FONT_FAMILY}; font-size: 10px; font-weight: 600; "
            f"letter-spacing: 1.2px; color: {NEON_MINT}; background: transparent; border: none;"
        )
        brand_text_col.addWidget(brand_name)
        brand_text_col.addWidget(brand_sub)

        brand_row.addWidget(logo_label)
        brand_row.addLayout(brand_text_col)
        brand_row.addStretch()
        sidebar_layout.addLayout(brand_row)

        # New Chat Button with geometric hexagon-plus icon
        self._new_chat_btn = QPushButton("  New Session")
        self._new_chat_btn.setIcon(make_geometric_icon("new_chat", 18, "#070A14"))
        self._new_chat_btn.setIconSize(QSize(18, 18))
        self._new_chat_btn.setCursor(Qt.PointingHandCursor)
        self._new_chat_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 {ELECTRIC_VIOLET},
                    stop:1 {NEON_MINT}
                );
                color: #070A14;
                font-family: {FONT_FAMILY};
                font-size: 13px;
                font-weight: 700;
                border: none;
                border-radius: 12px;
                padding: 10px 14px;
            }}
            QPushButton:hover {{
                background-color: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #B366F9,
                    stop:1 #5BF7CB
                );
            }}
            QPushButton:disabled {{
                background-color: rgba(51, 65, 85, 160);
                color: #94A3B8;
            }}
            """
        )
        self._new_chat_btn.clicked.connect(self._start_new_session)
        sidebar_layout.addWidget(self._new_chat_btn)

        history_label = QLabel("CONVERSATIONS")
        history_label.setStyleSheet(
            f"font-family: {FONT_FAMILY}; color: {TEXT_MUTED}; font-size: 10px; "
            "font-weight: 700; letter-spacing: 1.2px; background: transparent; border: none;"
        )
        sidebar_layout.addWidget(history_label)

        self._session_list = QListWidget()
        self._session_list.setIconSize(QSize(15, 15))
        self._session_list.setStyleSheet(
            f"""
            QListWidget {{
                background-color: rgba(8, 12, 26, 130);
                color: {TEXT_PRIMARY};
                font-family: {FONT_FAMILY};
                font-size: 13px;
                border: 1px solid rgba(148, 163, 184, 28);
                border-radius: 12px;
                padding: 6px;
                outline: none;
            }}
            QListWidget::item {{
                padding: 9px 10px;
                margin-bottom: 3px;
                border-radius: 9px;
            }}
            QListWidget::item:selected {{
                background-color: rgba(46, 242, 184, 34);
                border: 1px solid rgba(46, 242, 184, 120);
                color: {NEON_MINT};
                font-weight: 600;
            }}
            QListWidget::item:hover:!selected {{
                background-color: rgba(157, 78, 221, 35);
            }}
            {SCROLLBAR_QSS}
            """
        )
        self._session_list.itemClicked.connect(self._on_session_clicked)
        self._session_list.itemChanged.connect(self._on_session_renamed)
        sidebar_layout.addWidget(self._session_list, stretch=1)

        # Sidebar Footer Controls
        sidebar_actions = QHBoxLayout()
        sidebar_actions.setSpacing(8)

        self._rename_chat_btn = QPushButton(" Rename")
        self._rename_chat_btn.setIcon(make_geometric_icon("rename", 15, TEXT_PRIMARY))
        self._rename_chat_btn.setCursor(Qt.PointingHandCursor)
        self._rename_chat_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: rgba(24, 32, 58, 190);
                color: {TEXT_PRIMARY};
                font-family: {FONT_FAMILY};
                font-size: 12px;
                border: 1px solid rgba(148, 163, 184, 45);
                border-radius: 10px;
                padding: 7px 10px;
            }}
            QPushButton:hover {{
                border-color: {NEON_MINT};
                color: {NEON_MINT};
            }}
            QPushButton:disabled {{ color: #64748B; }}
            """
        )
        self._rename_chat_btn.clicked.connect(self._trigger_rename_selected)

        self._delete_chat_btn = QPushButton(" Delete")
        self._delete_chat_btn.setIcon(make_geometric_icon("delete", 15, "#FDA4AF"))
        self._delete_chat_btn.setCursor(Qt.PointingHandCursor)
        self._delete_chat_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: rgba(24, 32, 58, 190);
                color: #FDA4AF;
                font-family: {FONT_FAMILY};
                font-size: 12px;
                border: 1px solid rgba(251, 113, 133, 55);
                border-radius: 10px;
                padding: 7px 10px;
            }}
            QPushButton:hover {{
                background-color: rgba(159, 18, 57, 130);
                color: #FFFFFF;
            }}
            QPushButton:disabled {{ color: #64748B; }}
            """
        )
        self._delete_chat_btn.clicked.connect(self._delete_current_session)

        sidebar_actions.addWidget(self._rename_chat_btn)
        sidebar_actions.addWidget(self._delete_chat_btn)
        sidebar_layout.addLayout(sidebar_actions)

        # --- Right Central Messaging Card ---
        chat_card = QFrame()
        chat_card.setObjectName("chatCard")
        chat_card.setStyleSheet(
            f"""
            QFrame#chatCard {{
                background-color: {GLASS_CARD};
                border: 1px solid rgba(46, 242, 184, 58);
                border-radius: 18px;
            }}
            """
        )

        main_layout = QVBoxLayout(chat_card)
        main_layout.setContentsMargins(16, 14, 16, 16)
        main_layout.setSpacing(12)

        # Top Bar
        top_bar = QHBoxLayout()
        status_dot = QLabel("●")
        status_dot.setStyleSheet(
            f"color: {NEON_MINT}; font-size: 10px; background: transparent; border: none;"
        )
        title_label = QLabel("Faery Chat Session")
        title_label.setStyleSheet(
            f"font-family: {FONT_FAMILY}; color: {TEXT_PRIMARY}; font-size: 14px; "
            "font-weight: 600; background: transparent; border: none;"
        )

        self._model_combo = QComboBox()
        available_models = self._service.list_chat_models() or AVAILABLE_MODELS
        self._model_combo.addItems(available_models)
        self._model_combo.setStyleSheet(
            f"""
            QComboBox {{
                background-color: rgba(10, 15, 30, 210);
                color: {NEON_MINT};
                font-family: {FONT_FAMILY};
                font-size: 12px;
                font-weight: 600;
                border: 1px solid rgba(46, 242, 184, 85);
                border-radius: 10px;
                padding: 6px 12px;
                min-width: 150px;
            }}
            QComboBox:hover {{
                border-color: {ELECTRIC_VIOLET};
            }}
            QComboBox::drop-down {{
                border: none;
                width: 22px;
            }}
            QComboBox QAbstractItemView {{
                background-color: #0D1224;
                color: {TEXT_PRIMARY};
                selection-background-color: rgba(46, 242, 184, 45);
                selection-color: {NEON_MINT};
                border: 1px solid rgba(157, 78, 221, 90);
                border-radius: 8px;
                padding: 4px;
            }}
            """
        )
        self._model_combo.currentTextChanged.connect(self._on_model_changed)

        top_bar.addWidget(status_dot)
        top_bar.addWidget(title_label)
        top_bar.addStretch()
        top_bar.addWidget(self._model_combo)
        main_layout.addLayout(top_bar)

        # Scrollable Chat Viewport
        self._scroll_area = QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.viewport().setAutoFillBackground(False)
        self._scroll_area.setStyleSheet(
            f"""
            QScrollArea {{
                background-color: rgba(7, 10, 22, 145);
                border: 1px solid rgba(148, 163, 184, 28);
                border-radius: 14px;
            }}
            {SCROLLBAR_QSS}
            """
        )

        self._messages_container = QWidget()
        self._messages_container.setStyleSheet("background: transparent;")
        self._messages_layout = QVBoxLayout(self._messages_container)
        self._messages_layout.setContentsMargins(10, 14, 10, 14)
        self._messages_layout.setSpacing(6)
        self._messages_layout.addStretch()

        self._scroll_area.setWidget(self._messages_container)
        main_layout.addWidget(self._scroll_area, stretch=1)

        # Input Row
        input_row = QHBoxLayout()
        input_row.setSpacing(10)

        self._input_box = ChatInputBox()
        self._input_box.submit_requested.connect(self._sounds.play_click)
        self._input_box.submit_requested.connect(self._send_message)

        self._send_btn = QPushButton("Send")
        self._send_btn.setIcon(make_geometric_icon("send", 16, "#070A14"))
        self._send_btn.setFixedSize(102, 74)
        self._send_btn.setCursor(Qt.PointingHandCursor)
        self._send_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 {NEON_MINT},
                    stop:1 {ELECTRIC_VIOLET}
                );
                color: #070A14;
                font-family: {FONT_FAMILY};
                font-size: 14px;
                font-weight: 700;
                border: none;
                border-radius: 14px;
            }}
            QPushButton:hover {{
                background-color: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #5BF7CB,
                    stop:1 #B366F9
                );
            }}
            QPushButton:disabled {{
                background-color: rgba(51, 65, 85, 160);
                color: #94A3B8;
            }}
            """
        )
        apply_glow(self._send_btn, ELECTRIC_VIOLET, blur=18)
        self._send_btn.clicked.connect(self._send_message)

        input_row.addWidget(self._input_box, stretch=1)
        input_row.addWidget(self._send_btn)
        main_layout.addLayout(input_row)

        splitter.addWidget(sidebar)
        splitter.addWidget(chat_card)
        splitter.setSizes([270, 810])

    # --- Session & Messaging Logic ---

    def _load_initial_state(self) -> None:
        self._refresh_session_list()
        sessions = self._storage.list_sessions()
        if sessions:
            self._load_session(sessions[0]["id"])
            self._sync_titles_on_startup()
        else:
            self._start_new_session()

    def _refresh_session_list(self) -> None:
        node_icon = make_geometric_icon("chat_node", 15, NEON_MINT)
        self._session_list.blockSignals(True)
        try:
            self._session_list.clear()
            for session in self._storage.list_sessions():
                item = QListWidgetItem(node_icon, session["title"])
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

    def _sync_titles_on_startup(self) -> None:
        available_models = {
            self._model_combo.itemText(i) for i in range(self._model_combo.count())
        }
        fallback_model = self._model_combo.currentText()

        to_update: list[tuple[str, str, list[dict]]] = []
        for session in self._storage.list_sessions():
            if session["is_custom_title"]:
                continue
            messages = self._storage.get_messages(session["id"])
            if len(messages) < 2 or len(messages) <= session["titled_message_count"]:
                continue
            model_name = (
                session["model"] if session["model"] in available_models else fallback_model
            )
            to_update.append((session["id"], model_name, messages))

        if to_update:
            self._startup_title_worker = StartupTitleSyncWorker(self._service, to_update)
            self._startup_title_worker.title_generated.connect(self._on_title_generated)
            self._startup_title_worker.start()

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
            session = self._storage.get_session(session_id)
            if session:
                self._session_list.blockSignals(True)
                item.setText(session["title"])
                self._session_list.blockSignals(False)
            return

        self._storage.rename_session(session_id, new_title, is_custom=True)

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

        self._send_btn.pressed.connect(self._sounds.play_click)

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
            self._sounds.play_bubble()
            self._active_bot_bubble.set_text(chunk)
            self._first_chunk = False
        else:
            self._active_bot_bubble.append_text(chunk)
        self._scroll_to_bottom()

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