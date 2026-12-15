import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path


class ChatStorage:
    """Persists chat sessions and messages in a local SQLite database."""

    def __init__(self, db_path: str = "data/chat_history.db") -> None:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON;")
        self._init_tables()

    def _init_tables(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                model TEXT NOT NULL,
                system_prompt TEXT NOT NULL,
                is_custom_title INTEGER NOT NULL DEFAULT 0,
                titled_message_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'model')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
            );
            """
        )

        columns = {
            row["name"]
            for row in self._conn.execute("PRAGMA table_info(sessions)").fetchall()
        }
        if "is_custom_title" not in columns:
            self._conn.execute(
                "ALTER TABLE sessions ADD COLUMN is_custom_title INTEGER NOT NULL DEFAULT 0"
            )
        if "titled_message_count" not in columns:
            self._conn.execute(
                "ALTER TABLE sessions ADD COLUMN titled_message_count INTEGER NOT NULL DEFAULT 0"
            )

        self._conn.commit()

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def create_session(self, title: str, model: str, system_prompt: str) -> str:
        session_id = uuid.uuid4().hex
        now = self._now()
        clean_title = (title.strip().splitlines()[0] if title.strip() else "New Chat")[:45]
        if len(title.strip()) > 45:
            clean_title += "..."

        self._conn.execute(
            """
            INSERT INTO sessions (id, title, model, system_prompt, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, clean_title, model, system_prompt, now, now),
        )
        self._conn.commit()
        return session_id

    def list_sessions(self) -> list[dict]:
        rows = self._conn.execute(
            "SELECT id, title, model, system_prompt, is_custom_title, "
            "titled_message_count, created_at, updated_at "
            "FROM sessions ORDER BY updated_at DESC"
        ).fetchall()
        return [dict(row) for row in rows]

    def get_session(self, session_id: str) -> dict | None:
        row = self._conn.execute(
            "SELECT id, title, model, system_prompt, is_custom_title, "
            "titled_message_count, created_at, updated_at "
            "FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
        return dict(row) if row else None

    def rename_session(
        self,
        session_id: str,
        new_title: str,
        is_custom: bool = True,
        titled_message_count: int | None = None,
    ) -> None:
        clean = new_title.strip()
        if not clean:
            return
        if titled_message_count is not None:
            self._conn.execute(
                "UPDATE sessions SET title = ?, is_custom_title = ?, "
                "titled_message_count = ? WHERE id = ?",
                (clean[:80], 1 if is_custom else 0, titled_message_count, session_id),
            )
        else:
            self._conn.execute(
                "UPDATE sessions SET title = ?, is_custom_title = ? WHERE id = ?",
                (clean[:80], 1 if is_custom else 0, session_id),
            )
        self._conn.commit()

    def update_session_model(self, session_id: str, model: str) -> None:
        self._conn.execute(
            "UPDATE sessions SET model = ?, updated_at = ? WHERE id = ?",
            (model, self._now(), session_id),
        )
        self._conn.commit()

    def delete_session(self, session_id: str) -> None:
        self._conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        self._conn.commit()

    def add_message(self, session_id: str, role: str, content: str) -> None:
        now = self._now()
        self._conn.execute(
            """
            INSERT INTO messages (session_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, role, content, now),
        )
        self._conn.execute(
            "UPDATE sessions SET updated_at = ? WHERE id = ?",
            (now, session_id),
        )
        self._conn.commit()

    def get_messages(self, session_id: str) -> list[dict]:
        rows = self._conn.execute(
            "SELECT id, role, content, created_at FROM messages "
            "WHERE session_id = ? ORDER BY id ASC",
            (session_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def close(self) -> None:
        self._conn.close()