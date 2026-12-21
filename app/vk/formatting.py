"""Markdown и HTML ответа → текст VK и ``format_data``.

VK рисует полужирный, курсив, подчёркивание и ссылку только по диапазонам
UTF-16. Маркеры модели в чат не уходят.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass, field

_FENCE = re.compile(r"```[^\n`]*\n?(.*?)```", re.DOTALL)
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)\s*$", re.MULTILINE)
_LINK = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)")
_HTML_PAIR = re.compile(
    r"<(b|strong|i|em|u|ins|s|strike|del|code|a)\b([^>]*)>(.*?)</\1>",
    re.IGNORECASE | re.DOTALL,
)
_HTML_HREF = re.compile(r"""href\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_HTML_VOID = re.compile(r"</?(?:br|p|span|tg-emoji)\b[^>]*>", re.IGNORECASE)
_BOLD = re.compile(r"\*\*(.+?)\*\*|__(.+?)__", re.DOTALL)
_STRIKE = re.compile(r"~~(.+?)~~", re.DOTALL)
_ITALIC = re.compile(
    r"(?<!\*)\*(?!\*)(?!\s)([^*\n]+?)(?<!\s)\*(?!\*)"
    r"|(?<![\w])_(?!_)(?!\s)([^_\n]+?)(?<!\s)_(?![\w])"
)
_CODE = re.compile(r"`([^`\n]+)`")
_PLACEHOLDER = "\x00{}\x00"
_STYLE_TAGS = {
    "b": "bold",
    "strong": "bold",
    "i": "italic",
    "em": "italic",
    "u": "underline",
    "ins": "underline",
}


@dataclass
class FormattedText:
    """Видимый текст и диапазоны оформления для VK."""

    text: str
    items: list[dict[str, object]] = field(default_factory=list)

    def format_data(self) -> str | None:
        """JSON ``format_data`` или ``None``, если оформлять нечего."""
        if not self.items:
            return None
        return json.dumps(
            {"version": "1", "items": self.items},
            ensure_ascii=False,
            separators=(",", ":"),
        )


def utf16_len(text: str) -> int:
    """Длина в кодовых единицах UTF-16, как считает VK."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def to_plain(text: str) -> str:
    """Текст без маркеров разметки."""
    return format_outgoing(text).text


def format_outgoing(text: str) -> FormattedText:
    """Готовит исходящее сообщение: плоский текст и ``format_data``."""
    if not text:
        return FormattedText("")
    source = html.unescape(text)
    held: list[str] = []
    protected = _protect_fences(source, held)
    protected = _HTML_VOID.sub(_void_to_text, protected)
    if held:
        return _format_restored(protected, held)
    plain, items = _render(protected)
    return FormattedText(plain, _merge_items(items))


def clip_formatted(text: str, limit: int) -> FormattedText:
    """Префикс видимого текста не длиннее ``limit`` символов."""
    formatted = format_outgoing(text)
    if limit <= 0 or not formatted.text:
        return FormattedText("")
    if len(formatted.text) <= limit:
        return formatted
    clipped = formatted.text[:limit]
    return FormattedText(clipped, slice_items(formatted.items, 0, utf16_len(clipped)))


def split_formatted(text: str, limit: int) -> list[FormattedText]:
    """Режет видимый текст на куски и сдвигает диапазоны оформления."""
    formatted = format_outgoing(text)
    if limit <= 0 or not formatted.text:
        return []
    chunks: list[FormattedText] = []
    start = 0
    plain = formatted.text
    while start < len(plain):
        piece = plain[start : start + limit]
        start_u = utf16_len(plain[:start])
        end_u = start_u + utf16_len(piece)
        chunks.append(
            FormattedText(piece, slice_items(formatted.items, start_u, end_u))
        )
        start += limit
    return chunks


def slice_items(
    items: list[dict[str, object]], start: int, end: int
) -> list[dict[str, object]]:
    """Обрезает диапазоны по UTF-16 и сдвигает их к началу куска."""
    sliced: list[dict[str, object]] = []
    for item in items:
        offset = _as_int(item["offset"])
        length = _as_int(item["length"])
        left = max(offset, start)
        right = min(offset + length, end)
        if left >= right:
            continue
        clipped = dict(item)
        clipped["offset"] = left - start
        clipped["length"] = right - left
        sliced.append(clipped)
    return sliced


def _format_restored(protected: str, held: list[str]) -> FormattedText:
    """Собирает текст заново, когда блоки кода вернули исходную длину."""
    parts: list[str] = []
    items: list[dict[str, object]] = []
    cursor = 0
    offset = 0
    for index, chunk in enumerate(held):
        token = _PLACEHOLDER.format(index)
        found = protected.find(token, cursor)
        if found == -1:
            break
        head_plain, head_items = _render(protected[cursor:found])
        parts.append(head_plain)
        items.extend(_shift_items(head_items, offset))
        offset += utf16_len(head_plain)
        body = _fence_body(chunk)
        parts.append(body)
        offset += utf16_len(body)
        cursor = found + len(token)
    tail_plain, tail_items = _render(protected[cursor:])
    parts.append(tail_plain)
    items.extend(_shift_items(tail_items, offset))
    return FormattedText("".join(parts), _merge_items(items))


def _render(text: str) -> tuple[str, list[dict[str, object]]]:
    if not text:
        return "", []
    parts: list[str] = []
    items: list[dict[str, object]] = []
    offset = 0
    pos = 0
    for match in _HEADING.finditer(text):
        chunk_plain, chunk_items = _render_inline(text[pos : match.start()])
        parts.append(chunk_plain)
        items.extend(_shift_items(chunk_items, offset))
        offset += utf16_len(chunk_plain)
        title_plain, title_items = _render_inline(match.group(2))
        parts.append(title_plain)
        items.extend(_shift_items(title_items, offset))
        if title_plain:
            items.append(
                {
                    "type": "bold",
                    "offset": offset,
                    "length": utf16_len(title_plain),
                }
            )
        offset += utf16_len(title_plain)
        pos = match.end()
    tail_plain, tail_items = _render_inline(text[pos:])
    parts.append(tail_plain)
    items.extend(_shift_items(tail_items, offset))
    return "".join(parts), items


def _render_inline(text: str) -> tuple[str, list[dict[str, object]]]:
    parts: list[str] = []
    items: list[dict[str, object]] = []
    offset = 0
    pos = 0
    while pos < len(text):
        match, kind = _next_inline(text, pos)
        if match is None:
            parts.append(text[pos:])
            break
        if match.start() > pos:
            raw = text[pos : match.start()]
            parts.append(raw)
            offset += utf16_len(raw)
        inner, url, style = _inline_payload(match, kind)
        if inner == match.group(0) and not url and not style:
            parts.append(inner)
            offset += utf16_len(inner)
            pos = match.end()
            continue
        inner_plain, inner_items = _render_inline(inner)
        parts.append(inner_plain)
        items.extend(_shift_items(inner_items, offset))
        length = utf16_len(inner_plain)
        if length and style:
            items.append({"type": style, "offset": offset, "length": length})
        if length and url:
            items.append(
                {
                    "type": "url",
                    "offset": offset,
                    "length": length,
                    "url": url,
                }
            )
        offset += length
        pos = match.end()
    return "".join(parts), items


def _next_inline(text: str, pos: int) -> tuple[re.Match[str] | None, str]:
    candidates: list[tuple[re.Match[str], str]] = []
    for kind, pattern in (
        ("link", _LINK),
        ("html", _HTML_PAIR),
        ("code", _CODE),
        ("bold", _BOLD),
        ("strike", _STRIKE),
        ("italic", _ITALIC),
    ):
        match = pattern.search(text, pos)
        if match is not None:
            candidates.append((match, kind))
    if not candidates:
        return None, ""
    return min(candidates, key=lambda item: (item[0].start(), -len(item[0].group(0))))


def _inline_payload(
    match: re.Match[str], kind: str
) -> tuple[str, str | None, str | None]:
    if kind == "link":
        return match.group(1), match.group(2), None
    if kind == "html":
        tag = match.group(1).lower()
        inner = match.group(3)
        if tag == "a":
            href = _HTML_HREF.search(match.group(2) or "")
            url = href.group(1) if href else None
            return inner, url, None
        if tag == "code":
            return inner, None, None
        if tag in {"s", "strike", "del"}:
            return inner, None, None
        return inner, None, _STYLE_TAGS.get(tag)
    if kind == "code":
        return match.group(1), None, None
    if kind == "bold":
        return match.group(1) or match.group(2) or "", None, "bold"
    if kind == "strike":
        return match.group(1), None, None
    italic = match.group(1) or match.group(2) or ""
    if italic and any(char.isalpha() for char in italic):
        return italic, None, "italic"
    return match.group(0), None, None


def _protect_fences(text: str, held: list[str]) -> str:
    def _hold(match: re.Match[str]) -> str:
        held.append(match.group(0))
        return _PLACEHOLDER.format(len(held) - 1)

    return _FENCE.sub(_hold, text)


def _fence_body(chunk: str) -> str:
    match = _FENCE.fullmatch(chunk)
    if match is None:
        return chunk.strip("`")
    return match.group(1).strip("\n")


def _void_to_text(match: re.Match[str]) -> str:
    tag = match.group(0).lower()
    if tag.startswith("<br") or tag.startswith("</p") or tag.startswith("<p"):
        return "\n"
    return ""


def _shift_items(
    items: list[dict[str, object]], offset: int
) -> list[dict[str, object]]:
    if not offset:
        return items
    shifted: list[dict[str, object]] = []
    for item in items:
        moved = dict(item)
        moved["offset"] = _as_int(item["offset"]) + offset
        shifted.append(moved)
    return shifted


def _as_int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"ожидалось целое, получено {type(value)!r}")
    return value


def _merge_items(items: list[dict[str, object]]) -> list[dict[str, object]]:
    if not items:
        return []
    ordered = sorted(
        items,
        key=lambda item: (
            _as_int(item["offset"]),
            str(item["type"]),
            _as_int(item["length"]),
        ),
    )
    merged: list[dict[str, object]] = []
    for item in ordered:
        if (
            merged
            and merged[-1]["type"] == item["type"]
            and merged[-1].get("url") == item.get("url")
            and _as_int(merged[-1]["offset"]) + _as_int(merged[-1]["length"])
            == _as_int(item["offset"])
        ):
            merged[-1]["length"] = _as_int(merged[-1]["length"]) + _as_int(
                item["length"]
            )
            continue
        if (
            merged
            and merged[-1]["type"] == item["type"]
            and merged[-1].get("url") == item.get("url")
            and _as_int(merged[-1]["offset"]) == _as_int(item["offset"])
            and _as_int(merged[-1]["length"]) == _as_int(item["length"])
        ):
            continue
        merged.append(dict(item))
    return merged
