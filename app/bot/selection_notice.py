"""Сообщение в чат после выбора персоны или темы.

Очистка чата удаляет служебные реплики из chrome. Это сообщение туда не
попадает и остаётся в переписке.
"""

from __future__ import annotations

import structlog

from app.bot.constants import _KEEP_OUTGOING, _MENU_ANCHOR, _SKIP_PERSONA_HEADER
from app.bot.models import _reply_menu, _topic_display_name
from app.storage.assistant_storage import AssistantStorage, AssistantStorageError
from app.storage.persona_icons import persona_label
from app.storage.topic_history import TopicHistoryStorage, TopicStorageError
from app.vk.fsm import FSMContext
from app.vk.types import InlineKeyboardMarkup, Message, is_message_id

logger = structlog.get_logger("AssistAI.selection_notice")


def selection_notice(
    persona_name: str, topic_name: str, *, icon: str | None = None
) -> str:
    """Две строки: персона с иконкой и тема."""
    persona = persona_label(persona_name, icon)
    topic = " ".join(topic_name.split()) or "Общая"
    return f"Персона: {persona}\nТема: {topic}"


async def send_active_selection(
    message: Message,
    assistant_storage: AssistantStorage,
    topic_storage: TopicHistoryStorage,
    assistant_id: str,
    state: FSMContext | None = None,
) -> None:
    """Пишет в чат имена выбранных персоны и темы и обновляет нижние кнопки."""
    try:
        notice = await _notice_text(
            message.chat.id, assistant_storage, topic_storage, assistant_id
        )
    except (AssistantStorageError, TopicStorageError):
        logger.warning(
            "active_selection_notice_failed",
            chat_id=message.chat.id,
            assistant_id=assistant_id,
        )
        return
    if notice is None:
        return
    text, menu = notice
    keep = _KEEP_OUTGOING.set(True)
    skip = _SKIP_PERSONA_HEADER.set(True)
    try:
        sent = await message.answer(text, reply_markup=menu)
    finally:
        _KEEP_OUTGOING.reset(keep)
        _SKIP_PERSONA_HEADER.reset(skip)
    message_id = getattr(sent, "message_id", None)
    if state is not None and is_message_id(message_id):
        await state.update_data({_MENU_ANCHOR: message_id})


async def _notice_text(
    chat_id: int,
    assistant_storage: AssistantStorage,
    topic_storage: TopicHistoryStorage,
    assistant_id: str,
) -> tuple[str, InlineKeyboardMarkup] | None:
    profiles = await assistant_storage.list_assistants(chat_id)
    profile = next((item for item in profiles if item.id == assistant_id), None)
    if profile is None:
        logger.warning(
            "active_selection_persona_missing",
            chat_id=chat_id,
            assistant_id=assistant_id,
        )
        return None
    topic_id = await topic_storage.get_active_topic(chat_id, assistant_id)
    topics = await topic_storage.list_topics(chat_id, assistant_id)
    found = next((item["name"] for item in topics if item["id"] == topic_id), "")
    topic_name = _topic_display_name(found) if found else "Общая"
    label = persona_label(profile.name, profile.icon)
    return (
        selection_notice(profile.name, topic_name, icon=profile.icon),
        _reply_menu(label, topic_name),
    )
