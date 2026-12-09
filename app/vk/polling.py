"""Bots Long Poll: server, key, ts и failed 1/2/3."""

from __future__ import annotations

import asyncio
from typing import Any

import structlog

from app.vk.errors import VkNetworkError

logger = structlog.get_logger("vk.poll")


async def run_long_poll(bot: Any, dispatcher: Any, *, wait: int = 25) -> None:
    """Крутит Long Poll, пока задачу не отменят.

    ``ts`` сдвигается только после успешной обработки пачки. Три подряд
    сбоя на том же ``ts`` пропускают пачку, чтобы цикл не встал.
    """
    server = ""
    key = ""
    ts: str | int = "0"
    pause = 1.0
    poison_hits = 0
    poison_ts: str | None = None
    while True:
        if not server or not key:
            try:
                fresh = await bot.client.get_longpoll_server()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("vk_longpoll_server_failed", error=str(exc), pause=pause)
                await asyncio.sleep(pause)
                pause = min(pause * 2, 30.0)
                continue
            server = str(fresh.get("server") or "")
            key = str(fresh.get("key") or "")
            ts = fresh.get("ts") or ts
            pause = 1.0
            continue
        try:
            body = await bot.client.poll_once(server, key, ts, wait=wait)
        except asyncio.CancelledError:
            raise
        except VkNetworkError as exc:
            logger.warning("vk_poll_retry", error=str(exc), pause=pause)
            await asyncio.sleep(pause)
            pause = min(pause * 2, 30.0)
            continue
        except Exception:
            logger.exception("vk_poll_failed")
            await asyncio.sleep(pause)
            pause = min(pause * 2, 30.0)
            continue
        failed = body.get("failed")
        if failed in {1, "1"}:
            ts = body.get("ts") or ts
            continue
        if failed in {2, "2"}:
            key = ""
            continue
        if failed in {3, "3"}:
            server = ""
            key = ""
            continue
        updates = body.get("updates") or []
        if not isinstance(updates, list):
            updates = []
        next_ts = str(body.get("ts") or ts)
        pause = 1.0
        broken = False
        for update in updates:
            if not isinstance(update, dict):
                continue
            try:
                await dispatcher.feed(bot, update)
            except Exception:
                logger.exception("vk_update_failed")
                broken = True
                break
        if not broken:
            ts = next_ts
            poison_hits = 0
            poison_ts = None
            continue
        if next_ts != poison_ts:
            poison_ts = next_ts
            poison_hits = 1
        else:
            poison_hits += 1
        if poison_hits >= 3:
            logger.error("vk_update_poison_skipped", ts=ts, next_ts=next_ts)
            ts = next_ts
            poison_hits = 0
            poison_ts = None
            continue
        await asyncio.sleep(pause)
        pause = min(pause * 2, 30.0)
