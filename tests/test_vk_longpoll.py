"""failed 1 обновляет ts, 2 сбрасывает key, 3 — server и key."""

from __future__ import annotations

import asyncio

import pytest

from app.vk.polling import run_long_poll


class _Client:
    def __init__(self, polls: list[dict[str, object]]) -> None:
        self.polls = list(polls)
        self.servers = 0
        self.seen: list[tuple[str, str, str]] = []
        self._done = asyncio.Event()

    async def get_longpoll_server(self) -> dict[str, str]:
        self.servers += 1
        return {
            "server": f"https://lp/{self.servers}",
            "key": f"k{self.servers}",
            "ts": "5",
        }

    async def poll_once(
        self, server: str, key: str, ts: str | int, *, wait: int = 25
    ) -> dict[str, object]:
        del wait
        self.seen.append((server, key, str(ts)))
        if not self.polls:
            self._done.set()
            await asyncio.Event().wait()
            return {"ts": ts, "updates": []}
        return self.polls.pop(0)


@pytest.mark.asyncio
async def test_failed_codes(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _no_sleep(_seconds: float) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", _no_sleep)
    client = _Client(
        [
            {"failed": 1, "ts": "9"},
            {"failed": 2},
            {"failed": 3},
        ]
    )

    class _Bot:
        def __init__(self) -> None:
            self.client = client

    class _Dispatcher:
        async def feed(self, *_args: object) -> None:
            return None

    task = asyncio.create_task(run_long_poll(_Bot(), _Dispatcher()))
    try:
        await asyncio.wait_for(client._done.wait(), timeout=2)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert client.seen[0][2] == "5"
    assert client.seen[1][2] == "9"
    assert client.servers >= 2
