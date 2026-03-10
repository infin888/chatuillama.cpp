# LocalChat

LocalChat is a **Python 3.12+ Windows desktop app** built with **PySide6**.
It is a local-first chat UI for a running `llama.cpp` server exposing the OpenAI-compatible endpoint:

- `http://localhost:8080/v1/chat/completions`

## Features

- Persistent conversations in SQLite
- Conversation list: create, rename, delete, duplicate, pin, search
- Multiline composer
- Streaming assistant output with stop button
- Regenerate last response
- Edit prior user message and resend from that point
- Per-chat system prompt
- Global and per-chat generation settings
- Export to Markdown / JSON / TXT
- Diagnostics panel
- Dark mode by default
- Clean architecture (`ui`, `services`, `integrations`, `storage`, `models`, `utils`)
- Type hints throughout

## Quick start

```bash
python -m venv .venv
. .venv/Scripts/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e .[dev]
python -m localchat
```

## Environment

Copy `.env.example` to `.env` if you want to track custom values manually.
By default app targets `http://localhost:8080`.

## Running tests and lint

```bash
pytest
ruff check .
```

## Project structure

```text
src/localchat/
  app.py
  ui/main_window.py
  services/chat_service.py
  integrations/llama_client.py
  storage/{database.py,repository.py}
  models/entities.py
  utils/markdown.py
tests/
scripts/package_windows.ps1
```

## Packaging for Windows

A helper script is provided:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\package_windows.ps1
```

The script installs PyInstaller and generates a single-file executable in `dist/LocalChat.exe`.

## Constraints in v1

- No embedded inference runtime
- No server-side memory reliance (full history sent each request)
- No RAG/plugins/tool-calling/attachments

