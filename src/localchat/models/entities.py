from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class GenerationSettings(BaseModel):
    model: str = "local-model"
    temperature: float = 0.7
    top_p: float = 0.95
    max_tokens: int = 1024
    stream: bool = True


class Diagnostics(BaseModel):
    status: str = "idle"
    latency_ms: int | None = None
    error: str | None = None
    request_preview: str = ""


class ChatMessage(BaseModel):
    role: str
    content: str


@dataclass(slots=True)
class Conversation:
    id: int
    title: str
    pinned: bool
    system_prompt: str
    settings_json: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(slots=True)
class MessageRow:
    id: int
    conversation_id: int
    role: str
    content: str
    created_at: datetime

    def to_chat_message(self) -> ChatMessage:
        return ChatMessage(role=self.role, content=self.content)


def merge_settings(global_settings: GenerationSettings, overrides: str | None) -> dict[str, Any]:
    merged = global_settings.model_dump()
    if overrides:
        merged.update(GenerationSettings.model_validate_json(overrides).model_dump())
    return merged
