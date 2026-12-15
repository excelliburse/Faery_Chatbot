from PySide6.QtCore import QThread, Signal
from app.backend.gemma_service import GemmaService


class ChatWorker(QThread):
    """Executes streaming API calls off the main GUI thread."""

    chunk_received = Signal(str)
    finished_response = Signal()
    error_occurred = Signal(str)

    def __init__(self, service: GemmaService, prompt: str) -> None:
        super().__init__()
        self._service = service
        self._prompt = prompt

    def run(self) -> None:
        try:
            for text_chunk in self._service.stream_message(self._prompt):
                if self.isInterruptionRequested():
                    break
                self.chunk_received.emit(text_chunk)
            self.finished_response.emit()
        except Exception as exc:
            self.error_occurred.emit(str(exc))