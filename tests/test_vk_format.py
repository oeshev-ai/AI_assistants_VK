"""Разметка ответа модели уходит в VK как format_data."""

from __future__ import annotations

import json

import pytest

from app.vk.formatting import (
    clip_formatted,
    format_outgoing,
    split_formatted,
    utf16_len,
)
from app.vk.types import Bot


def test_markdown_and_html_become_vk_ranges() -> None:
    formatted = format_outgoing(
        "**<b>Привет</b>** 🌤 [сайт](https://vk.com)\n*курсив* и <u>линия</u>"
    )
    assert formatted.text == "Привет 🌤 сайт\nкурсив и линия"
    assert {"type": "bold", "offset": 0, "length": 6} in formatted.items
    assert {
        "type": "url",
        "offset": 10,
        "length": 4,
        "url": "https://vk.com",
    } in formatted.items
    assert {"type": "italic", "offset": 15, "length": 6} in formatted.items
    assert {"type": "underline", "offset": 24, "length": 5} in formatted.items


def test_emoji_offsets_are_utf16() -> None:
    formatted = format_outgoing("😀 **жир**")
    assert formatted.text == "😀 жир"
    assert utf16_len("😀 ") == 3
    assert formatted.items == [{"type": "bold", "offset": 3, "length": 3}]


def test_heading_and_code_keep_visible_text() -> None:
    formatted = format_outgoing("# Итог\nдальше `код` и ```\nprint(1)\n```")
    assert formatted.text == "Итог\nдальше код и print(1)"
    assert formatted.items == [{"type": "bold", "offset": 0, "length": 4}]


def test_clip_and_split_keep_bold_on_each_chunk() -> None:
    clipped = clip_formatted("**абвг**", 3)
    assert clipped.text == "абв"
    assert clipped.items == [{"type": "bold", "offset": 0, "length": 3}]
    chunks = split_formatted("**абвг**", 2)
    assert [chunk.text for chunk in chunks] == ["аб", "вг"]
    assert all(
        chunk.items == [{"type": "bold", "offset": 0, "length": 2}] for chunk in chunks
    )


class _CaptureClient:
    def __init__(self) -> None:
        self.sent: list[dict[str, object]] = []
        self.edited: list[dict[str, object]] = []

    async def send_message(self, chat_id: int, body: dict[str, object]) -> dict:
        self.sent.append(body)
        return {
            "peer_id": chat_id,
            "message_id": 9,
            "conversation_message_id": 3,
        }

    async def edit_message(
        self, peer_id: int, conversation_message_id: int, body: dict[str, object]
    ) -> None:
        del peer_id, conversation_message_id
        self.edited.append(body)


@pytest.mark.asyncio
async def test_send_and_edit_pass_format_data() -> None:
    client = _CaptureClient()
    bot = Bot(client)  # type: ignore[arg-type]
    await bot.send_message(4, "**жирный** и [сайт](https://vk.com)")
    await bot.edit_message_text("**правка**", chat_id=4, message_id=3)
    await bot.send_message(4, "просто текст")

    sent = client.sent[0]
    assert sent["text"] == "жирный и сайт"
    payload = json.loads(str(sent["format_data"]))
    assert payload["version"] == "1"
    assert {"type": "bold", "offset": 0, "length": 6} in payload["items"]
    assert {
        "type": "url",
        "offset": 9,
        "length": 4,
        "url": "https://vk.com",
    } in payload["items"]

    edited = client.edited[0]
    assert edited["text"] == "правка"
    assert json.loads(str(edited["format_data"]))["items"] == [
        {"type": "bold", "offset": 0, "length": 6}
    ]
    assert client.sent[1] == {"text": "просто текст"}
