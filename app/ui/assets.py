import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap


def resource_path(relative_path: str) -> Path:
    """Resolves asset paths for both normal execution and PyInstaller bundles."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / relative_path


def load_logo_pixmap(size: int = 64, fallback_letter: str = "A") -> QPixmap:
    """Loads assets/logo.png scaled cleanly, or draws a fallback badge if missing."""
    logo_file = resource_path("assets/logo.png")
    if logo_file.exists():
        pixmap = QPixmap(str(logo_file))
        if not pixmap.isNull():
            return pixmap.scaled(
                size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor("#2563eb"))
    painter.setPen(Qt.NoPen)
    radius = int(size * 0.22)
    painter.drawRoundedRect(0, 0, size, size, radius, radius)

    painter.setPen(QColor("#ffffff"))
    painter.setFont(QFont("Segoe UI", max(10, int(size * 0.45)), QFont.Bold))
    painter.drawText(pixmap.rect(), Qt.AlignCenter, fallback_letter[:1].upper())
    painter.end()
    return pixmap

def load_app_icon(fallback_letter: str = "F") -> QIcon:
    """Builds a multi-resolution QIcon for crisp Windows title bar and taskbar display."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(load_logo_pixmap(size, fallback_letter))
    return icon

def load_splash_pixmap(
    app_name: str, max_width: int = 560, max_height: int = 400
) -> QPixmap:
    """Loads assets/splash.png, scaling down proportionally if larger than max bounds."""
    splash_file = resource_path("assets/splash.png")
    if splash_file.exists():
        pixmap = QPixmap(str(splash_file))
        if not pixmap.isNull():
            if pixmap.width() > max_width or pixmap.height() > max_height:
                return pixmap.scaled(
                    max_width, max_height, Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
            return pixmap

    # Fallback splash card if assets/splash.png is not found
    width, height = 380, 320
    canvas = QPixmap(width, height)
    canvas.fill(QColor("#0f172a"))

    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QPen(QColor("#1e293b"), 2))
    painter.drawRect(1, 1, width - 2, height - 2)

    logo = load_logo_pixmap(136, fallback_letter=app_name)
    painter.drawPixmap((width - logo.width()) // 2, 48, logo)

    painter.setPen(QColor("#f8fafc"))
    painter.setFont(QFont("Segoe UI", 18, QFont.Bold))
    painter.drawText(0, 204, width, 36, Qt.AlignCenter, app_name)
    painter.end()
    return canvas