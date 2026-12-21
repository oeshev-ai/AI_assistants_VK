"""Длина и вид текста для VK.

Чанки ответа — 4000 символов, как раньше. Правка сообщения — не длиннее
4096, отправка целиком — не длиннее 9000. Разметка модели уходит в
``format_data``.
"""

from __future__ import annotations

from app.vk.formatting import clip_formatted, split_formatted, to_plain

__all__ = [
    "MAX_TEXT_LIMIT",
    "MAX_TEXT_SAFE",
    "VK_EDIT_TEXT_LIMIT",
    "VK_SEND_TEXT_LIMIT",
    "clip_max_text",
    "max_text_units",
    "split_max_text",
    "to_plain",
]

# Нарезка ответа. Потолок send — отдельно, чанки не раздуваем до 9000.
MAX_TEXT_LIMIT = 4000
MAX_TEXT_SAFE = 3900
VK_EDIT_TEXT_LIMIT = 4096
VK_SEND_TEXT_LIMIT = 9000


def max_text_units(text: str) -> int:
    """Длина в символах Unicode."""
    return len(text)


def clip_max_text(text: str, limit: int = MAX_TEXT_SAFE) -> str:
    """Префикс видимого текста не длиннее ``limit`` символов."""
    return clip_formatted(text, limit).text


def split_max_text(text: str, limit: int = MAX_TEXT_SAFE) -> list[str]:
    """Режет видимый текст на куски не длиннее ``limit`` символов."""
    return [chunk.text for chunk in split_formatted(text, limit)]
