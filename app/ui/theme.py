import math
import random
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QWidget

# Palette matched to the Fairy Logo
BG_MIDNIGHT = "#070A14"
BG_CHARCOAL = "#0D1224"
GLASS_DARK = "rgba(13, 18, 36, 200)"
GLASS_CARD = "rgba(18, 25, 48, 210)"
BORDER_SUBTLE = "rgba(148, 163, 184, 38)"

NEON_MINT = "#2EF2B8"
ELECTRIC_VIOLET = "#9D4EDD"
TEXT_PRIMARY = "#F1F5F9"
TEXT_MUTED = "#94A3B8"

FONT_FAMILY = '"Inter", "Segoe UI", "SF Pro Display", "Roboto", sans-serif'

SCROLLBAR_QSS = """
QScrollBar:vertical {
    background: transparent;
    width: 6px;
    margin: 4px 2px 4px 0px;
}
QScrollBar::handle:vertical {
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(157, 78, 221, 160),
        stop:1 rgba(46, 242, 184, 160)
    );
    border-radius: 3px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 #A855F7,
        stop:1 #2EF2B8
    );
}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {
    background: none;
    height: 0px;
}
"""


def apply_glow(widget: QWidget, color: str = NEON_MINT, blur: int = 22) -> None:
    """Applies a subtle neon drop-shadow glow to a widget."""
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, 0)
    effect.setColor(QColor(color))
    widget.setGraphicsEffect(effect)


def make_geometric_icon(kind: str, size: int = 18, color: str = NEON_MINT) -> QIcon:
    """Draws crisp minimalist geometric vector icons for the sidebar & controls."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing)

    pen = QPen(QColor(color), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)

    if kind == "new_chat":
        # Geometric hexagon + inner plus
        cx, cy, r = size / 2, size / 2, size * 0.40
        poly = QPainterPath()
        for i in range(6):
            angle = math.radians(60 * i - 30)
            pt = QPointF(cx + r * math.cos(angle), cy + r * math.sin(angle))
            if i == 0:
                poly.moveTo(pt)
            else:
                poly.lineTo(pt)
        poly.closeSubpath()
        p.drawPath(poly)
        p.drawLine(QPointF(cx - 3.2, cy), QPointF(cx + 3.2, cy))
        p.drawLine(QPointF(cx, cy - 3.2), QPointF(cx, cy + 3.2))

    elif kind == "chat_node":
        # Circuit-inspired diamond node for chat history items
        cx, cy, r = size / 2, size / 2, size * 0.34
        path = QPainterPath()
        path.moveTo(cx, cy - r)
        path.lineTo(cx + r, cy)
        path.lineTo(cx, cy + r)
        path.lineTo(cx - r, cy)
        path.closeSubpath()
        p.drawPath(path)
        p.setBrush(QColor(ELECTRIC_VIOLET))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), 2.0, 2.0)

    elif kind == "rename":
        # Minimalist geometric edit glyph
        p.drawLine(QPointF(size * 0.22, size * 0.78), QPointF(size * 0.76, size * 0.24))
        p.drawLine(QPointF(size * 0.62, size * 0.20), QPointF(size * 0.80, size * 0.38))
        p.drawLine(QPointF(size * 0.20, size * 0.80), QPointF(size * 0.36, size * 0.78))

    elif kind == "delete":
        # Minimalist geometric X inside frame
        m = size * 0.26
        p.drawRoundedRect(QRectF(m * 0.6, m * 0.6, size - m * 1.2, size - m * 1.2), 3, 3)
        p.drawLine(QPointF(m * 1.2, m * 1.2), QPointF(size - m * 1.2, size - m * 1.2))
        p.drawLine(QPointF(size - m * 1.2, m * 1.2), QPointF(m * 1.2, size - m * 1.2))

    elif kind == "send":
        # Futuristic geometric arrow
        path = QPainterPath()
        path.moveTo(size * 0.18, size * 0.22)
        path.lineTo(size * 0.86, size * 0.50)
        path.lineTo(size * 0.18, size * 0.78)
        path.lineTo(size * 0.34, size * 0.50)
        path.closeSubpath()
        p.drawPath(path)

    p.end()
    return QIcon(pixmap)


@dataclass
class _Particle:
    x: float  # normalized 0..1
    y: float  # normalized 0..1
    speed: float
    radius: float
    alpha: int
    is_sparkle: bool
    is_mint: bool


class CyberFaeryBackdrop(QWidget):
    """Background canvas with midnight gradient, border circuit lines, and floating particles."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._particles: list[_Particle] = [
            _Particle(
                x=random.random(),
                y=random.random(),
                speed=random.uniform(0.0005, 0.0016),
                radius=random.uniform(1.5, 4.2),
                alpha=random.randint(45, 135),
                is_sparkle=random.random() < 0.28,
                is_mint=random.random() < 0.55,
            )
            for _ in range(28)
        ]

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)  # ~30 FPS gentle drift

    def _tick(self) -> None:
        for pt in self._particles:
            pt.y -= pt.speed
            if pt.y < -0.03:
                pt.y = 1.03
                pt.x = random.random()
        self.update()

    def paintEvent(self, event) -> None:
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        # 1. Deep midnight-blue to charcoal gradient
        bg = QLinearGradient(0, 0, w, h)
        bg.setColorAt(0.0, QColor("#060812"))
        bg.setColorAt(0.5, QColor("#0A0F20"))
        bg.setColorAt(1.0, QColor("#0E1326"))
        p.fillRect(0, 0, w, h, bg)

        # 2. Subtle violet (top-left) and mint (bottom-right) ambient aura
        violet_glow = QRadialGradient(QPointF(w * 0.14, h * 0.14), max(w, h) * 0.45)
        violet_glow.setColorAt(0.0, QColor(157, 78, 221, 34))
        violet_glow.setColorAt(1.0, QColor(157, 78, 221, 0))
        p.fillRect(0, 0, w, h, violet_glow)

        mint_glow = QRadialGradient(QPointF(w * 0.88, h * 0.86), max(w, h) * 0.45)
        mint_glow.setColorAt(0.0, QColor(46, 242, 184, 28))
        mint_glow.setColorAt(1.0, QColor(46, 242, 184, 0))
        p.fillRect(0, 0, w, h, mint_glow)

        # 3. Faint circuit-line textures along the borders
        self._draw_border_circuits(p, w, h)

        # 4. Floating digital particles & 4-point sparkles
        for pt in self._particles:
            px, py = pt.x * w, pt.y * h
            color = QColor(46, 242, 184, pt.alpha) if pt.is_mint else QColor(168, 85, 247, pt.alpha)
            p.setBrush(color)
            p.setPen(Qt.NoPen)

            if pt.is_sparkle:
                r = pt.radius * 1.7
                star = QPainterPath()
                star.moveTo(px, py - r)
                star.quadTo(px, py, px + r, py)
                star.quadTo(px, py, px, py + r)
                star.quadTo(px, py, px - r, py)
                star.quadTo(px, py, px, py - r)
                p.drawPath(star)
            else:
                p.drawEllipse(QPointF(px, py), pt.radius * 0.65, pt.radius * 0.65)

        p.end()

    def _draw_border_circuits(self, p: QPainter, w: int, h: int) -> None:
        # Top-right neon mint circuit traces
        mint_pen = QPen(QColor(46, 242, 184, 34), 1.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(mint_pen)
        p.setBrush(Qt.NoBrush)

        tr_traces = [
            [(w - 180, 14), (w - 90, 14), (w - 64, 40), (w - 20, 40)],
            [(w - 130, 26), (w - 82, 26), (w - 46, 62), (w - 46, 120)],
            [(w - 22, 76), (w - 22, 165), (w - 42, 185)],
        ]
        for pts in tr_traces:
            for i in range(len(pts) - 1):
                p.drawLine(QPointF(*pts[i]), QPointF(*pts[i + 1]))
            p.drawEllipse(QPointF(*pts[-1]), 3.0, 3.0)

        # Bottom-left electric violet circuit traces
        violet_pen = QPen(QColor(168, 85, 247, 36), 1.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(violet_pen)

        bl_traces = [
            [(18, h - 170), (18, h - 84), (44, h - 58), (44, h - 22)],
            [(34, h - 135), (34, h - 92), (76, h - 50), (150, h - 50)],
            [(16, h - 24), (110, h - 24), (132, h - 42)],
        ]
        for pts in bl_traces:
            for i in range(len(pts) - 1):
                p.drawLine(QPointF(*pts[i]), QPointF(*pts[i + 1]))
            p.drawEllipse(QPointF(*pts[-1]), 3.0, 3.0)