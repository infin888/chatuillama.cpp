from __future__ import annotations

import httpx

from localchat.integrations.llama_client import LlamaClient
from localchat.models.entities import ChatMessage


def test_stream_parses_sse(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    lines = [
        b'data: {"choices":[{"delta":{"content":"Hi"}}]}',
        b'data: {"choices":[{"delta":{"content":"!"}}]}',
        b"data: [DONE]",
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"\n".join(lines))

    transport = httpx.MockTransport(handler)

    class FakeClient(httpx.Client):
        def __init__(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            super().__init__(transport=transport)

    monkeypatch.setattr(httpx, "Client", FakeClient)

    client = LlamaClient()
    out = list(client.stream_chat([ChatMessage(role="user", content="x")], {}, lambda: False))
    assert "".join(out) == "Hi!"
