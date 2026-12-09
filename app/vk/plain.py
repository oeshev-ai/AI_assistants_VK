"""Текст VK: без parse_mode, markdown и HTML снимаются, эмодзи остаются."""

from __future__ import annotations

import re

_HTML = re.compile(r"</?[^>]+>")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_MARKERS = ("**", "__", "~~", "`")


def to_plain(text: str) -> str:
    """Плоский текст для ``messages.send`` / ``messages.edit``."""
    if not text:
        return ""
    cleaned = _HTML.sub("", text)
    cleaned = _LINK.sub(r"\1", cleaned)
    for marker in _MARKERS:
        cleaned = cleaned.replace(marker, "")
    return cleaned
