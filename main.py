import ctypes
import sys
from PySide6.QtCore import QElapsedTimer, Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox, QSplashScreen

from app.backend.gemma_service import GemmaService
from app.backend.storage import ChatStorage
from app.config import AI_DISPLAY_NAME, GEMINI_API_KEY, SPLASH_DURATION_MS
from app.ui.assets import load_app_icon, load_splash_pixmap
from app.ui.main_window import MainWindow


def main() -> int:
    # Tell Windows to use this app's icon on the taskbar instead of python.exe's icon
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "faery.chatbot.desktop.1"
        )

    app = QApplication(sys.argv)
    app.setWindowIcon(load_app_icon(AI_DISPLAY_NAME))

    # 1. Show splash art immediately
    splash_pixmap = load_splash_pixmap(AI_DISPLAY_NAME)
    splash = QSplashScreen(
        splash_pixmap,
        Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint,
    )
    if splash_pixmap.hasAlphaChannel():
        splash.setAttribute(Qt.WA_TranslucentBackground)
    splash.show()
    app.processEvents()

    timer = QElapsedTimer()
    timer.start()

    # 2. Initialize backend & main window
    try:
        service = GemmaService(api_key=GEMINI_API_KEY)
    except ValueError as exc:
        splash.close()
        QMessageBox.critical(None, "Configuration Error", str(exc))
        return 1

    storage = ChatStorage()
    window = MainWindow(service=service, storage=storage)

    # 3. Reveal MainWindow after splash duration
    remaining_ms = max(0, SPLASH_DURATION_MS - timer.elapsed())

    def show_main_window() -> None:
        window.show()
        splash.finish(window)

    QTimer.singleShot(remaining_ms, show_main_window)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())