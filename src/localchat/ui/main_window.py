from __future__ import annotations

import json
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QDockWidget,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from localchat.models.entities import Diagnostics, GenerationSettings
from localchat.services.chat_service import ChatService
from localchat.storage.repository import ChatRepository
from localchat.utils.markdown import MarkdownRenderer


class StreamWorker(QObject):
    token = Signal(str)
    done = Signal()
    error = Signal(str)

    def __init__(self, stream_factory) -> None:  # type: ignore[no-untyped-def]
        super().__init__()
        self.stream_factory = stream_factory

    def run(self) -> None:
        try:
            for chunk in self.stream_factory():
                self.token.emit(chunk)
            self.done.emit()
        except Exception as exc:  # noqa: BLE001
            self.error.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self, repo: ChatRepository, service: ChatService) -> None:
        super().__init__()
        self.repo = repo
        self.service = service
        self.renderer = MarkdownRenderer()
        self.current_conversation_id = service.ensure_conversation()
        self.global_settings = GenerationSettings.model_validate(repo.get_global_settings() or {})
        self.stop_event = threading.Event()
        self.edit_message_id: int | None = None
        self.diagnostics = Diagnostics()
        self._build_ui()
        self._load_conversations()
        self._load_transcript()

    def _build_ui(self) -> None:
        self.setWindowTitle("LocalChat")
        self.resize(1280, 860)
        self.setStyleSheet("QWidget { background-color: #1e1e1e; color: #ddd; }")

        root = QSplitter()
        left = QWidget()
        left_layout = QVBoxLayout(left)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search conversations")
        self.search.textChanged.connect(self._load_conversations)
        self.list_widget = QListWidget()
        self.list_widget.itemSelectionChanged.connect(self._select_conversation)

        button_row = QHBoxLayout()
        for label, fn in [
            ("New", self._new_chat),
            ("Rename", self._rename_chat),
            ("Delete", self._delete_chat),
            ("Duplicate", self._duplicate_chat),
            ("Pin", self._toggle_pin_chat),
        ]:
            btn = QPushButton(label)
            btn.clicked.connect(fn)
            button_row.addWidget(btn)

        left_layout.addWidget(self.search)
        left_layout.addWidget(self.list_widget)
        left_layout.addLayout(button_row)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        self.transcript = QTextBrowser()
        self.transcript.setOpenExternalLinks(True)
        self.system_prompt = QLineEdit()
        self.system_prompt.setPlaceholderText("Per-chat system prompt")
        self.system_prompt.editingFinished.connect(self._save_system_prompt)

        self.composer = QPlainTextEdit()
        self.composer.setPlaceholderText("Type message... (Shift+Enter for newline)")
        self.composer.setMaximumHeight(150)

        controls = QHBoxLayout()
        for label, fn in [
            ("Send", self._send),
            ("Stop", self._stop),
            ("Regenerate", self._regenerate),
            ("Edit Last User", self._edit_last_user_message),
            ("Save Settings", self._save_chat_settings),
            ("Export", self._export),
        ]:
            btn = QPushButton(label)
            btn.clicked.connect(fn)
            controls.addWidget(btn)

        self.chat_settings = QLineEdit(json.dumps(self.global_settings.model_dump(), indent=None))
        self.chat_settings.setPlaceholderText("Per-chat settings JSON")

        right_layout.addWidget(self.transcript)
        right_layout.addWidget(QLabel("System prompt"))
        right_layout.addWidget(self.system_prompt)
        right_layout.addWidget(QLabel("Per-chat generation settings (JSON override)"))
        right_layout.addWidget(self.chat_settings)
        right_layout.addWidget(self.composer)
        right_layout.addLayout(controls)

        root.addWidget(left)
        root.addWidget(right)
        self.setCentralWidget(root)

        self.diagnostics_label = QLabel("idle")
        dock = QDockWidget("Diagnostics")
        wrapper = QWidget()
        wrap_layout = QVBoxLayout(wrapper)
        wrap_layout.addWidget(self.diagnostics_label)
        dock.setWidget(wrapper)
        self.addDockWidget(Qt.BottomDockWidgetArea, dock)

    def _load_conversations(self) -> None:
        self.list_widget.clear()
        for conv in self.repo.list_conversations(self.search.text()):
            item = QListWidgetItem(("📌 " if conv.pinned else "") + conv.title)
            item.setData(Qt.ItemDataRole.UserRole, conv.id)
            self.list_widget.addItem(item)
            if conv.id == self.current_conversation_id:
                self.list_widget.setCurrentItem(item)

    def _select_conversation(self) -> None:
        item = self.list_widget.currentItem()
        if not item:
            return
        self.current_conversation_id = int(item.data(Qt.ItemDataRole.UserRole))
        conv = self.repo.get_conversation(self.current_conversation_id)
        if conv is None:
            return
        self.system_prompt.setText(conv.system_prompt)
        self.chat_settings.setText(conv.settings_json or "")
        self._load_transcript()

    def _new_chat(self) -> None:
        self.current_conversation_id = self.repo.create_conversation("New Chat")
        self._load_conversations()

    def _rename_chat(self) -> None:
        title, ok = QInputDialog.getText(self, "Rename", "Conversation title")
        if ok and title.strip():
            self.repo.rename_conversation(self.current_conversation_id, title.strip())
            self._load_conversations()

    def _delete_chat(self) -> None:
        self.repo.delete_conversation(self.current_conversation_id)
        self.current_conversation_id = self.service.ensure_conversation()
        self._load_conversations()
        self._load_transcript()

    def _duplicate_chat(self) -> None:
        self.current_conversation_id = self.repo.duplicate_conversation(
            self.current_conversation_id
        )
        self._load_conversations()

    def _toggle_pin_chat(self) -> None:
        conv = self.repo.get_conversation(self.current_conversation_id)
        if conv:
            self.repo.set_pinned(conv.id, not conv.pinned)
            self._load_conversations()

    def _load_transcript(self) -> None:
        messages = self.repo.list_messages(self.current_conversation_id)
        blocks: list[str] = []
        for msg in messages:
            rendered = self.renderer.render(msg.content)
            blocks.append(f"<h3>[{msg.id}] {msg.role.upper()}</h3>{rendered}<hr/>")
        self.transcript.setHtml("".join(blocks))

    def _save_system_prompt(self) -> None:
        self.repo.save_system_prompt(self.current_conversation_id, self.system_prompt.text())

    def _run_stream(self, stream_factory) -> None:  # type: ignore[no-untyped-def]
        self.stop_event.clear()
        self.thread = QThread(self)
        self.worker = StreamWorker(stream_factory)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.token.connect(self._on_token)
        self.worker.done.connect(self._on_done)
        self.worker.error.connect(self._on_error)
        self.worker.done.connect(self.thread.quit)
        self.worker.error.connect(self.thread.quit)
        self.thread.start()

    def _send(self) -> None:
        text = self.composer.toPlainText().strip()
        if not text:
            return
        self.composer.clear()
        msg_id = self.edit_message_id
        self.edit_message_id = None

        if msg_id is None:
            factory = lambda: self.service.send_user_message(  # noqa: E731
                self.current_conversation_id,
                text,
                self.global_settings,
                self.stop_event.is_set,
            )
        else:
            factory = lambda: self.service.edit_user_message_and_resend(  # noqa: E731
                self.current_conversation_id,
                msg_id,
                text,
                self.global_settings,
                self.stop_event.is_set,
            )

        self._load_transcript()
        self.streaming_buffer = ""
        self._run_stream(factory)

    def _regenerate(self) -> None:
        self.streaming_buffer = ""
        self._run_stream(
            lambda: self.service.regenerate_last_response(  # noqa: E731
                self.current_conversation_id,
                self.global_settings,
                self.stop_event.is_set,
            )
        )

    def _stop(self) -> None:
        self.stop_event.set()

    def _edit_last_user_message(self) -> None:
        for msg in reversed(self.repo.list_messages(self.current_conversation_id)):
            if msg.role == "user":
                self.edit_message_id = msg.id
                self.composer.setPlainText(msg.content)
                return
        QMessageBox.information(self, "LocalChat", "No user message to edit.")

    def _save_chat_settings(self) -> None:
        text = self.chat_settings.text().strip()
        if not text:
            self.repo.save_settings(self.current_conversation_id, {})
            return
        parsed = json.loads(text)
        self.repo.save_settings(self.current_conversation_id, parsed)

    def _export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export",
            "conversation.md",
            "Markdown (*.md);;JSON (*.json);;Text (*.txt)",
        )
        if not path:
            return
        messages = self.repo.list_messages(self.current_conversation_id)
        suffix = Path(path).suffix.lower()
        if suffix == ".json":
            content = json.dumps([m.__dict__ for m in messages], indent=2, default=str)
        elif suffix == ".txt":
            content = "\n\n".join([f"{m.role}:\n{m.content}" for m in messages])
        else:
            content = "\n\n".join([f"## {m.role}\n\n{m.content}" for m in messages])
        Path(path).write_text(content, encoding="utf-8")

    def _on_token(self, token: str) -> None:
        self.streaming_buffer += token
        preview = self.transcript.toHtml() + self.renderer.render(
            f"\n\n### ASSISTANT (streaming)\n{self.streaming_buffer}"
        )
        self.transcript.setHtml(preview)
        self.diagnostics.status = "streaming"
        self.diagnostics_label.setText(f"Status: {self.diagnostics.status}")

    def _on_done(self) -> None:
        self._load_transcript()
        self.diagnostics.status = "done"
        self.diagnostics_label.setText(f"Status: {self.diagnostics.status}")

    def _on_error(self, error: str) -> None:
        self.diagnostics.status = "error"
        self.diagnostics.error = error
        self.diagnostics_label.setText(f"Status: error | {error}")
