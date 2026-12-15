from collections.abc import Generator
from google import genai
from google.genai import types


class GemmaService:
    """Manages online Gemma/Gemini chat sessions via the Google GenAI SDK."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing. Please set it in your .env file.")
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(api_version="v1beta"),
        )
        self._chat = None
        self._current_model: str = ""

    def list_chat_models(self) -> list[str]:
        """Returns available generateContent model IDs, prioritizing Gemma models."""
        models: list[str] = []
        for m in self._client.models.list():
            actions = (
                getattr(m, "supported_actions", None)
                or getattr(m, "supported_generation_methods", None)
                or []
            )
            if "generateContent" in actions and m.name:
                models.append(m.name.removeprefix("models/"))

        gemma_models = [name for name in models if "gemma" in name.lower()]
        other_models = [name for name in models if "gemma" not in name.lower()]
        return gemma_models + other_models

    def start_new_chat(
        self,
        model_name: str,
        system_prompt: str = "",
        saved_messages: list[dict] | None = None,
        temperature: float = 0.7,
    ) -> None:
        """Initializes a chat session, optionally restoring saved conversation history."""
        history: list[types.Content] = []

        if system_prompt.strip():
            history.extend(
                [
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_text(
                                text=f"Follow these instructions for our entire conversation:\n{system_prompt.strip()}"
                            )
                        ],
                    ),
                    types.Content(
                        role="model",
                        parts=[types.Part.from_text(text="Understood. I will follow those instructions.")],
                    ),
                ]
            )

        if saved_messages:
            for msg in saved_messages:
                history.append(
                    types.Content(
                        role=msg["role"],
                        parts=[types.Part.from_text(text=msg["content"])],
                    )
                )
            # Ensure alternating user/model turns if a previous turn was interrupted
            if history and history[-1].role == "user":
                history.append(
                    types.Content(
                        role="model",
                        parts=[types.Part.from_text(text="(Previous response interrupted.)")],
                    )
                )

        config = types.GenerateContentConfig(temperature=temperature)
        self._current_model = model_name
        self._chat = self._client.chats.create(
            model=model_name,
            config=config,
            history=history or None,
        )

    def generate_title_from_messages(
        self, model_name: str, messages: list[dict]
    ) -> str:
        """Generates a concise 3-6 word summary title from a conversation's messages."""
        if not messages:
            return ""

        # Condense to recent messages (capped to keep the prompt fast and lightweight)
        recent = messages[-8:]
        transcript_lines = []
        for msg in recent:
            speaker = "User" if msg["role"] == "user" else "Assistant"
            transcript_lines.append(f"{speaker}: {msg['content'][:300]}")
        transcript = "\n".join(transcript_lines)

        prompt = (
            "Summarize this conversation into a short title of 3 to 6 words. "
            "Return ONLY the title text with no quotes, markdown, or trailing punctuation.\n\n"
            f"{transcript}"
        )
        response = self._client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.3),
        )
        title = (response.text or "").strip().strip("\"'.,:;!?")
        return title[:60] if title else ""

    def stream_message(self, user_message: str) -> Generator[str, None, None]:
        """Sends a user message and yields response text chunks as they arrive."""
        if self._chat is None:
            raise RuntimeError("Chat session has not been initialized.")

        response_stream = self._chat.send_message_stream(user_message)
        for chunk in response_stream:
            if chunk.text:
                yield chunk.text