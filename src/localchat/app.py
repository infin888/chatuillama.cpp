from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from localchat.integrations.llama_client import LlamaClient
from localchat.services.chat_service import ChatService
from localchat.storage.database import Database
from localchat.storage.repository import ChatRepository
from localchat.ui.main_window import MainWindow


def run() -> None:
    app = QApplication(sys.argv)
    data_dir = Path.home() / "AppData" / "Local" / "LocalChat"
    db = Database(data_dir / "localchat.db")
    repo = ChatRepository(db)
    client = LlamaClient()
    service = ChatService(repo, client)
    window = MainWindow(repo, service)
    window.show()
    sys.exit(app.exec())
