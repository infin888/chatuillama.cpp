from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from localchat.models.entities import Conversation, MessageRow
from localchat.storage.database import Database


class ChatRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create_conversation(self, title: str = "New Chat") -> int:
        with self.db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO conversations(title, updated_at) VALUES (?, CURRENT_TIMESTAMP)",
                (title,),
            )
            return int(cur.lastrowid)

    def list_conversations(self, query: str = "") -> list[Conversation]:
        sql = (
            "SELECT * FROM conversations WHERE title LIKE ? "
            "ORDER BY pinned DESC, updated_at DESC, id DESC"
        )
        with self.db.connect() as conn:
            rows = conn.execute(sql, (f"%{query}%",)).fetchall()
        return [
            Conversation(
                id=row["id"],
                title=row["title"],
                pinned=bool(row["pinned"]),
                system_prompt=row["system_prompt"],
                settings_json=row["settings_json"],
                created_at=datetime.fromisoformat(row["created_at"]),
                updated_at=datetime.fromisoformat(row["updated_at"]),
            )
            for row in rows
        ]

    def rename_conversation(self, conversation_id: int, title: str) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE conversations SET title=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (title, conversation_id),
            )

    def delete_conversation(self, conversation_id: int) -> None:
        with self.db.connect() as conn:
            conn.execute("DELETE FROM messages WHERE conversation_id=?", (conversation_id,))
            conn.execute("DELETE FROM conversations WHERE id=?", (conversation_id,))

    def duplicate_conversation(self, conversation_id: int) -> int:
        original = self.get_conversation(conversation_id)
        if original is None:
            raise ValueError("Conversation not found")
        new_id = self.create_conversation(f"{original.title} (Copy)")
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE conversations SET system_prompt=?, settings_json=? WHERE id=?",
                (original.system_prompt, original.settings_json, new_id),
            )
            messages = conn.execute(
                "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id",
                (conversation_id,),
            ).fetchall()
            conn.executemany(
                "INSERT INTO messages(conversation_id, role, content) VALUES (?, ?, ?)",
                [(new_id, row["role"], row["content"]) for row in messages],
            )
        return new_id

    def set_pinned(self, conversation_id: int, pinned: bool) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE conversations SET pinned=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (int(pinned), conversation_id),
            )

    def get_conversation(self, conversation_id: int) -> Conversation | None:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM conversations WHERE id=?",
                (conversation_id,),
            ).fetchone()
        if row is None:
            return None
        return Conversation(
            id=row["id"],
            title=row["title"],
            pinned=bool(row["pinned"]),
            system_prompt=row["system_prompt"],
            settings_json=row["settings_json"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def save_system_prompt(self, conversation_id: int, prompt: str) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE conversations SET system_prompt=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (prompt, conversation_id),
            )

    def save_settings(self, conversation_id: int, settings: dict[str, Any]) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE conversations SET settings_json=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (json.dumps(settings), conversation_id),
            )

    def add_message(self, conversation_id: int, role: str, content: str) -> int:
        with self.db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO messages(conversation_id, role, content) VALUES (?, ?, ?)",
                (conversation_id, role, content),
            )
            conn.execute(
                "UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (conversation_id,),
            )
            return int(cur.lastrowid)

    def update_message(self, message_id: int, content: str) -> None:
        with self.db.connect() as conn:
            conn.execute("UPDATE messages SET content=? WHERE id=?", (content, message_id))

    def list_messages(self, conversation_id: int) -> list[MessageRow]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE conversation_id=? ORDER BY id", (conversation_id,)
            ).fetchall()
        return [
            MessageRow(
                id=row["id"],
                conversation_id=row["conversation_id"],
                role=row["role"],
                content=row["content"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def delete_messages_after(self, conversation_id: int, message_id: int) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "DELETE FROM messages WHERE conversation_id=? AND id>?",
                (conversation_id, message_id),
            )

    def set_global_settings(self, settings: dict[str, Any]) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO app_settings(key, value) VALUES ('generation', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (json.dumps(settings),),
            )

    def get_global_settings(self) -> dict[str, Any] | None:
        with self.db.connect() as conn:
            row = conn.execute("SELECT value FROM app_settings WHERE key='generation'").fetchone()
        return json.loads(row["value"]) if row else None
