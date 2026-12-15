from PySide6.QtCore import QThread, Signal
from app.backend.gemma_service import GemmaService


class ChatWorker(QThread):
    """Executes streaming API calls off the main GUI thread."""

    chunk_received = Signal(str)
    finished_response = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, service: GemmaService, prompt: str) -> None:
        super().__init__()
        self._service = service
        self._prompt = prompt

    def run(self) -> None:
        full_reply: list[str] = []
        try:
            for text_chunk in self._service.stream_message(self._prompt):
                if self.isInterruptionRequested():
                    break
                full_reply.append(text_chunk)
                self.chunk_received.emit(text_chunk)
            self.finished_response.emit("".join(full_reply))
        except Exception as exc:
            self.error_occurred.emit(str(exc))


class TitleWorker(QThread):
    """Generates a summary title for a single session in the background."""

    title_generated = Signal(str, str, int)  # (session_id, generated_title, message_count)

    def __init__(
        self,
        service: GemmaService,
        session_id: str,
        model_name: str,
        messages: list[dict],
    ) -> None:
        super().__init__()
        self._service = service
        self._session_id = session_id
        self._model_name = model_name
        self._messages = messages

    def run(self) -> None:
        try:
            title = self._service.generate_title_from_messages(
                self._model_name, self._messages
            )
            if title:
                self.title_generated.emit(
                    self._session_id, title, len(self._messages)
                )
        except Exception:
            pass


class StartupTitleSyncWorker(QThread):
    """Re-summarizes saved chat titles sequentially when new messages exist."""

    title_generated = Signal(str, str, int)  # (session_id, updated_title, message_count)

    def __init__(
        self,
        service: GemmaService,
        sessions_with_messages: list[tuple[str, str, list[dict]]],
    ) -> None:
        super().__init__()
        self._service = service
        self._items = sessions_with_messages

    def run(self) -> None:
        for session_id, model_name, messages in self._items:
            if self.isInterruptionRequested():
                break
            try:
                title = self._service.generate_title_from_messages(
                    model_name, messages
                )
                if title:
                    self.title_generated.emit(session_id, title, len(messages))
            except Exception:
                continue