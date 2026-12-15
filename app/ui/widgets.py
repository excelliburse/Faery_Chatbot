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

from app.ui.theme import ELECTRIC_VIOLET, FONT_FAMILY, NEON_MINT, TEXT_PRIMARY


class ChatBubble(QWidget):
    """Glassmorphic rounded message card styled for User (violet) and AI (mint)."""

    def __init__(self, sender: str, text: str, is_user: bool) -> None:
        super().__init__()
        self._raw_text = text

        outer_layout = QHBoxLayout(self)
        outer_layout.setContentsMargins(10, 5, 10, 5)

        bubble = QFrame()
        bubble.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        bubble.setMaximumWidth(640)

        if is_user:
            bubble.setStyleSheet(
                f"""
                QFrame {{
                    background-color: qlineargradient(
                        x1:0, y1:0, x2:1, y2:1,
                        stop:0 rgba(124, 58, 237, 115),
                        stop:1 rgba(76, 29, 149, 130)
                    );
                    border: 1px solid rgba(168, 85, 247, 135);
                    border-radius: 16px;
                }}
                """
            )
            header_color = "#DDD6FE"
            outer_layout.addStretch()
            outer_layout.addWidget(bubble)
        else:
            bubble.setStyleSheet(
                """
                QFrame {
                    background-color: rgba(16, 23, 45, 218);
                    border: 1px solid rgba(46, 242, 184, 95);
                    border-radius: 16px;
                }
                """
            )
            header_color = NEON_MINT
            outer_layout.addWidget(bubble)
            outer_layout.addStretch()

        inner_layout = QVBoxLayout(bubble)
        inner_layout.setContentsMargins(16, 11, 16, 13)
        inner_layout.setSpacing(5)

        header = QLabel(sender.upper())
        header.setStyleSheet(
            f"font-family: {FONT_FAMILY}; font-size: 10px; font-weight: 700; "
            f"letter-spacing: 0.8px; color: {header_color}; "
            "background: transparent; border: none;"
        )

        self._body = QLabel(text)
        self._body.setWordWrap(True)
        self._body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._body.setStyleSheet(
            f"font-family: {FONT_FAMILY}; font-size: 14px; line-height: 1.45; "
            f"color: {TEXT_PRIMARY}; background: transparent; border: none;"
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
    """Glassmorphic input field that sends on Enter and inserts newline on Shift+Enter."""

    submit_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setPlaceholderText("Ask anything...  (Enter to send · Shift+Enter for new line)")
        self.setFixedHeight(74)
        self.setStyleSheet(
            f"""
            QPlainTextEdit {{
                background-color: rgba(14, 20, 40, 215);
                color: {TEXT_PRIMARY};
                border: 1px solid rgba(148, 163, 184, 55);
                border-radius: 14px;
                padding: 12px 14px;
                font-family: {FONT_FAMILY};
                font-size: 14px;
            }}
            QPlainTextEdit:focus {{
                border: 1px solid {NEON_MINT};
                background-color: rgba(17, 24, 48, 235);
            }}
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