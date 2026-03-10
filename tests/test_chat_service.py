from __future__ import annotations

from pathlib import Path

from localchat.models.entities import GenerationSettings
from localchat.services.chat_service import ChatService
from localchat.storage.database import Database
from localchat.storage.repository import ChatRepository


class FakeClient:
    def __init__(self) -> None:
        self.calls = []

    def stream_chat(self, messages, settings, should_stop):  # type: ignore[no-untyped-def]
        self.calls.append((messages, settings))
        for token in ["Hello", " world"]:
            if should_stop():
                break
            yield token


def test_send_and_regenerate(tmp_path: Path) -> None:
    repo = ChatRepository(Database(tmp_path / "test.db"))
    convo = repo.create_conversation("x")
    client = FakeClient()
    service = ChatService(repo, client)

    chunks = list(service.send_user_message(convo, "Hi", GenerationSettings(), lambda: False))
    assert "".join(chunks) == "Hello world"
    assert [m.role for m in repo.list_messages(convo)] == ["user", "assistant"]

    regen = list(service.regenerate_last_response(convo, GenerationSettings(), lambda: False))
    assert "".join(regen) == "Hello world"
    assert [m.role for m in repo.list_messages(convo)] == ["user", "assistant"]


def test_edit_resend_prunes_tail(tmp_path: Path) -> None:
    repo = ChatRepository(Database(tmp_path / "test.db"))
    convo = repo.create_conversation("x")
    first_user = repo.add_message(convo, "user", "old")
    repo.add_message(convo, "assistant", "answer")
    client = FakeClient()
    service = ChatService(repo, client)

    list(
        service.edit_user_message_and_resend(
            convo, first_user, "new", GenerationSettings(), lambda: False
        )
    )
    messages = repo.list_messages(convo)
    assert messages[0].content == "new"
    assert len(messages) == 2
