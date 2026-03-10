from __future__ import annotations

from collections.abc import Callable, Iterator

from localchat.integrations.llama_client import LlamaClient
from localchat.models.entities import ChatMessage, GenerationSettings, merge_settings
from localchat.storage.repository import ChatRepository


class ChatService:
    def __init__(self, repo: ChatRepository, client: LlamaClient) -> None:
        self.repo = repo
        self.client = client

    def ensure_conversation(self) -> int:
        conversations = self.repo.list_conversations()
        return conversations[0].id if conversations else self.repo.create_conversation("New Chat")

    def build_messages(self, conversation_id: int) -> list[ChatMessage]:
        conversation = self.repo.get_conversation(conversation_id)
        if conversation is None:
            raise ValueError("conversation missing")
        messages: list[ChatMessage] = []
        if conversation.system_prompt.strip():
            messages.append(ChatMessage(role="system", content=conversation.system_prompt))
        messages.extend([row.to_chat_message() for row in self.repo.list_messages(conversation_id)])
        return messages

    def send_user_message(
        self,
        conversation_id: int,
        user_text: str,
        global_settings: GenerationSettings,
        should_stop: Callable[[], bool],
    ) -> Iterator[str]:
        self.repo.add_message(conversation_id, "user", user_text)
        return self._generate(conversation_id, global_settings, should_stop)

    def regenerate_last_response(
        self,
        conversation_id: int,
        global_settings: GenerationSettings,
        should_stop: Callable[[], bool],
    ) -> Iterator[str]:
        messages = self.repo.list_messages(conversation_id)
        if not messages or messages[-1].role != "assistant":
            return iter([])
        with self.repo.db.connect() as conn:
            conn.execute("DELETE FROM messages WHERE id=?", (messages[-1].id,))
        return self._generate(conversation_id, global_settings, should_stop)

    def edit_user_message_and_resend(
        self,
        conversation_id: int,
        message_id: int,
        new_content: str,
        global_settings: GenerationSettings,
        should_stop: Callable[[], bool],
    ) -> Iterator[str]:
        self.repo.update_message(message_id, new_content)
        self.repo.delete_messages_after(conversation_id, message_id)
        return self._generate(conversation_id, global_settings, should_stop)

    def _generate(
        self,
        conversation_id: int,
        global_settings: GenerationSettings,
        should_stop: Callable[[], bool],
    ) -> Iterator[str]:
        conversation = self.repo.get_conversation(conversation_id)
        if conversation is None:
            return iter([])
        settings = merge_settings(global_settings, conversation.settings_json)
        history = self.build_messages(conversation_id)

        def token_stream() -> Iterator[str]:
            text = ""
            for token in self.client.stream_chat(history, settings, should_stop):
                text += token
                yield token
            if text:
                self.repo.add_message(conversation_id, "assistant", text)

        return token_stream()
