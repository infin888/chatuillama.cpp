from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterator

import httpx

from localchat.models.entities import ChatMessage


class LlamaClient:
    def __init__(self, base_url: str = "http://localhost:8080", timeout: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def stream_chat(
        self,
        messages: list[ChatMessage],
        settings: dict,
        should_stop: Callable[[], bool],
    ) -> Iterator[str]:
        payload = {"messages": [m.model_dump() for m in messages], **settings, "stream": True}
        url = f"{self.base_url}/v1/chat/completions"
        with httpx.Client(timeout=self.timeout) as client:
            with client.stream("POST", url, json=payload) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if should_stop():
                        break
                    if not line or not line.startswith("data:"):
                        continue
                    data = line.removeprefix("data:").strip()
                    if data == "[DONE]":
                        break
                    chunk = json.loads(data)
                    delta = chunk.get("choices", [{}])[0].get("delta", {}).get("content", "")
                    if delta:
                        yield delta

    def ping(self) -> tuple[bool, str, int]:
        started = time.perf_counter()
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(f"{self.base_url}/health")
                latency = int((time.perf_counter() - started) * 1000)
                return response.status_code < 500, f"HTTP {response.status_code}", latency
        except Exception as exc:  # noqa: BLE001
            latency = int((time.perf_counter() - started) * 1000)
            return False, str(exc), latency
