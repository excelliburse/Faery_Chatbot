from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class ChatBubble(QWidget):
    """A single user or assistant chat message bubble."""

    def __init__(self, sender: str, text: str, is_user: bool) -> None:
        super().__init__()
        self._raw_text = text

        outer_layout = QHBoxLayout(self)
        outer_layout.setContentsMargins(8, 4, 8, 4)

        bubble = QFrame()
        bubble.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        bubble.setMaximumWidth(620)

        if is_user:
            bubble.setStyleSheet(
                """
                QFrame {
                    background-color: #2563eb;
                    color: #ffffff;
                    border-radius: 12px;
                }
                """
            )
            outer_layout.addStretch()
            outer_layout.addWidget(bubble)
        else:
            bubble.setStyleSheet(
                """
                QFrame {
                    background-color: #1e293b;
                    color: #f1f5f9;
                    border: 1px solid #334155;
                    border-radius: 12px;
                }
                """
            )
            outer_layout.addWidget(bubble)
            outer_layout.addStretch()

        inner_layout = QVBoxLayout(bubble)
        inner_layout.setContentsMargins(12, 8, 12, 10)
        inner_layout.setSpacing(4)

        header = QLabel(sender)
        header.setStyleSheet(
            "font-size: 11px; font-weight: bold; color: #cbd5e1; background: transparent; border: none;"
        )

        self._body = QLabel(text)
        self._body.setWordWrap(True)
        self._body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._body.setStyleSheet(
            "font-size: 14px; background: transparent; border: none;"
        )

        inner_layout.addWidget(header)
        inner_layout.addWidget(self._body)

    def append_text(self, chunk: str) -> None:
        self._raw_text += chunk
        self._body.setText(self._raw_text)

    def set_text(self, text: str) -> None:
        self._raw_text = text
        self._body.setText(text)


class ChatInputBox(QPlainTextEdit):
    """Multi-line text input that sends on Enter and inserts newline on Shift+Enter."""

    submit_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setPlaceholderText("Message Faery... (Enter to send, Shift+Enter for new line)")
        self.setFixedHeight(76)
        self.setStyleSheet(
            """
            QPlainTextEdit {
                background-color: #0f172a;
                color: #f8fafc;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 8px;
                font-size: 14px;
            }
            QPlainTextEdit:focus {
                border: 1px solid #3b82f6;
            }
            """
        )

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and not (
            event.modifiers() & Qt.ShiftModifier
        ):
            event.accept()
            self.submit_requested.emit()
            return
        super().keyPressEvent(event)