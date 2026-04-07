import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

import httpx

from app.core.config import get_settings
from app.services.telegram.commands import TELEGRAM_BOT_COMMANDS

logger = logging.getLogger(__name__)


class TelegramBotClient:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def send_message(self, chat_id: int, text: str, reply_markup: dict | None = None) -> dict | None:
        if not self.settings.telegram_bot_token:
            logger.info(
                "telegram token missing; skipping send_message chat_id=%s text=%s reply_markup=%s",
                chat_id,
                text,
                reply_markup,
            )
            return None
        url = (
            f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
        )
        payload = {"chat_id": chat_id, "text": text}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            return response.json()

    async def edit_message_text(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        reply_markup: dict | None = None,
    ) -> dict | None:
        if not self.settings.telegram_bot_token:
            logger.info(
                "telegram token missing; skipping edit_message_text chat_id=%s message_id=%s text=%s",
                chat_id,
                message_id,
                text,
            )
            return None
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/editMessageText"
        payload = {"chat_id": chat_id, "message_id": message_id, "text": text}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            return response.json()

    async def delete_message(self, chat_id: int, message_id: int) -> dict | None:
        if not self.settings.telegram_bot_token:
            logger.info(
                "telegram token missing; skipping delete_message chat_id=%s message_id=%s",
                chat_id,
                message_id,
            )
            return None
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/deleteMessage"
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(url, json={"chat_id": chat_id, "message_id": message_id})
            response.raise_for_status()
            return response.json()

    async def send_chat_action(self, chat_id: int, action: str = "typing") -> None:
        if not self.settings.telegram_bot_token:
            logger.info(
                "telegram token missing; skipping send_chat_action chat_id=%s action=%s",
                chat_id,
                action,
            )
            return
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendChatAction"
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(url, json={"chat_id": chat_id, "action": action})
            response.raise_for_status()

    @asynccontextmanager
    async def keep_chat_action(self, chat_id: int, action: str = "typing", interval_seconds: float = 4.0):
        running = True

        async def _pump() -> None:
            await asyncio.sleep(interval_seconds)
            while running:
                try:
                    await self.send_chat_action(chat_id, action)
                except Exception:
                    logger.exception("Failed to send Telegram chat action chat_id=%s action=%s", chat_id, action)
                    return
                await asyncio.sleep(interval_seconds)

        await self.send_chat_action(chat_id, action)
        task = asyncio.create_task(_pump())
        try:
            yield
        finally:
            running = False
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def set_my_commands(self) -> None:
        if not self.settings.telegram_bot_token:
            logger.info("telegram token missing; skipping set_my_commands")
            return
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/setMyCommands"
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(url, json={"commands": TELEGRAM_BOT_COMMANDS})
            response.raise_for_status()
