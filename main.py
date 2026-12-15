import sys
from PySide6.QtWidgets import QApplication, QMessageBox

from app.backend.gemma_service import GemmaService
from app.backend.storage import ChatStorage
from app.config import GEMINI_API_KEY
from app.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)

    try:
        service = GemmaService(api_key=GEMINI_API_KEY)
    except ValueError as exc:
        QMessageBox.critical(None, "Configuration Error", str(exc))
        return 1

    storage = ChatStorage()
    window = MainWindow(service=service, storage=storage)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())