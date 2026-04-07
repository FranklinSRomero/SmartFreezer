from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.repositories.conversations import ConversationRepository
from app.db.repositories.drafts import DraftRepository
from app.db.repositories.inventory import InventoryRepository
from app.db.repositories.recommendations import RecommendationRepository
from app.db.repositories.reminders import ReminderRepository
from app.db.repositories.users import UserRepository
from app.domain.enums import DraftStatus
from app.services.conversation.conversation_state_service import ConversationStateService
from app.services.conversation.query_service import ConversationQueryService
from app.services.ingestion.audio_ingestion_service import AudioIngestionService
from app.services.ingestion.text_ingestion_service import TextIngestionService
from app.services.recommendations.recommendation_service import RecommendationService
from app.services.telegram.access_control import TelegramAccessControl
from app.services.telegram.bot_client import TelegramBotClient
from app.services.telegram.reply_builder import ReplyBuilder
from app.services.telegram.reply_payload import TelegramReply, clear_keyboard_reply


class MessageRouter:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.users = UserRepository(session)
        self.bot = TelegramBotClient()
        self.access = TelegramAccessControl()
        self.reply_builder = ReplyBuilder()
        self.text_ingestion = TextIngestionService(session)
        self.audio_ingestion = AudioIngestionService(session)
        self.drafts = DraftRepository(session)
        self.conversations = ConversationStateService(ConversationRepository(session))
        self.queries = ConversationQueryService(
            inventory=InventoryRepository(session),
            drafts=self.drafts,
            reminders=ReminderRepository(session),
            recommendations=RecommendationRepository(session),
        )

    async def route(self, parsed_update) -> None:
        message = parsed_update.message
        if message.chat.type != "private" or message.from_ is None:
            return

        user = await self.users.create_or_update(
            telegram_user_id=message.from_.id,
            telegram_chat_id=message.chat.id,
            language_code=message.from_.language_code or "es",
            timezone="America/Bogota",
        )
        is_static_allowed = self.access.is_static_allowed(message.from_.id, message.chat.id)
        if is_static_allowed and not getattr(user, "is_authorized", False):
            await self.users.mark_authorized(user.id)
            user.is_authorized = True

        if parsed_update.kind == "command":
            async with self.bot.keep_chat_action(message.chat.id, "typing"):
                text = message.text or ""
                if text.startswith("/start"):
                    await self._send_reply(
                        message.chat.id,
                        self.reply_builder.build_start(auth_required=not self._is_authorized(user)),
                    )
                elif text.startswith("/help"):
                    await self._send_reply(message.chat.id, self.reply_builder.build_help())
                elif text.startswith("/auth"):
                    await self._handle_auth_command(message.chat.id, user, text)
                elif not self._is_authorized(user):
                    await self._send_reply(message.chat.id, self.reply_builder.build_auth_required())
                elif text.startswith("/agregar"):
                    draft = await self.drafts.get_pending_by_user(user.id)
                    if draft is not None:
                        draft.status = DraftStatus.CANCELLED.value
                    await self.conversations.clear(user.id)
                    await self.session.flush()
                    await self._send_reply(
                        message.chat.id,
                        clear_keyboard_reply(
                            "Listo. Empecemos un registro nuevo. "
                            "Dime qué quieres guardar; puedes mandarme un solo texto o audio "
                            "con producto, cantidad y fecha."
                        ),
                    )
                elif text.startswith("/inventario"):
                    lots = await InventoryRepository(self.session).list_active_by_user(user.id)
                    await self._send_reply(message.chat.id, self.reply_builder.build_inventory_summary(lots))
                elif text.startswith("/estado"):
                    reply = await self.queries.state_summary(user)
                    await self._send_reply(message.chat.id, reply)
                elif text.startswith("/borradores"):
                    draft = await self.drafts.get_pending_by_user(user.id)
                    await self._send_reply(message.chat.id, self.reply_builder.build_draft_summary(draft))
                elif text.startswith("/recordatorios"):
                    reply = await self.queries.handle_intent("query_upcoming_reminders", user)
                    await self._send_reply(message.chat.id, reply or self.reply_builder.build_help())
                elif text.startswith("/vence_hoy"):
                    lots = await self.queries.expiring_today(user)
                    await self._send_reply(message.chat.id, self.reply_builder.build_upcoming_expirations(lots))
                elif text.startswith("/vence_semana"):
                    lots = await self.queries.expiring_this_week(user)
                    await self._send_reply(message.chat.id, self.reply_builder.build_upcoming_expirations(lots))
                elif text.startswith("/vence"):
                    reply = await self.queries.handle_intent("query_expiring_inventory", user)
                    await self._send_reply(message.chat.id, reply or self.reply_builder.build_help())
                elif text.startswith("/recomendar"):
                    streamer = _TelegramTextStreamer(self.bot, message.chat.id)
                    reply = await RecommendationService(
                        InventoryRepository(self.session), RecommendationRepository(self.session)
                    ).generate_for_user(user, on_partial_text=streamer.push)
                    await self._send_or_finalize_streamed_reply(message.chat.id, reply, streamer)
                elif text.startswith("/cancelar") or text.startswith("/cancel") or text.startswith("/cancela"):
                    await self._handle_cancel_command(message.chat.id, user)
                else:
                    await self._send_reply(message.chat.id, self.reply_builder.build_help())
            return

        if not self._is_authorized(user):
            async with self.bot.keep_chat_action(message.chat.id, "typing"):
                await self._send_reply(message.chat.id, self.reply_builder.build_auth_required())
            return

        if parsed_update.kind == "text":
            streamer = _TelegramTextStreamer(self.bot, message.chat.id)
            status = _TelegramStatusMessage(self.bot, message.chat.id)
            async with self.bot.keep_chat_action(message.chat.id, "typing"):
                await status.show("Procesando mensaje...")
                try:
                    reply = await self.text_ingestion.process(user, message.text or "", on_partial_text=streamer.push)
                finally:
                    await status.delete()
            await self._send_or_finalize_streamed_reply(message.chat.id, reply, streamer)
            return
        elif parsed_update.kind in {"voice", "audio"}:
            streamer = _TelegramTextStreamer(self.bot, message.chat.id)
            status = _TelegramStatusMessage(self.bot, message.chat.id)
            async with self.bot.keep_chat_action(message.chat.id, "typing"):
                await status.show("Procesando audio...")
                try:
                    file_id = message.voice.file_id if message.voice else message.audio.file_id
                    mime_type = message.voice.mime_type if message.voice else message.audio.mime_type
                    reply = await self.audio_ingestion.process(
                        user,
                        file_id,
                        mime_type,
                        on_partial_text=streamer.push,
                        on_status_update=status.update,
                    )
                finally:
                    await status.delete()
            await self._send_or_finalize_streamed_reply(message.chat.id, reply, streamer)
            return
        else:
            reply = self.reply_builder.build_unsupported()

        await self._send_reply(message.chat.id, reply)

    async def _send_reply(self, chat_id: int, reply: str | TelegramReply) -> None:
        if isinstance(reply, TelegramReply):
            await self.bot.send_message(chat_id, reply.text, reply.reply_markup)
            return
        await self.bot.send_message(chat_id, reply)

    async def _send_or_finalize_streamed_reply(
        self,
        chat_id: int,
        reply: str | TelegramReply,
        streamer: "_TelegramTextStreamer",
    ) -> None:
        if streamer.started:
            await streamer.finalize(reply)
            return
        await self._send_reply(chat_id, reply)

    def _is_authorized(self, user) -> bool:
        if not self.access.auth_required():
            return True
        telegram_user_id = getattr(user, "telegram_user_id", None)
        telegram_chat_id = getattr(user, "telegram_chat_id", None)
        if (
            telegram_user_id is not None
            and telegram_chat_id is not None
            and self.access.is_static_allowed(telegram_user_id, telegram_chat_id)
        ):
            return True
        return bool(getattr(user, "is_authorized", False))

    async def _handle_auth_command(self, chat_id: int, user, text: str) -> None:
        if not self.access.auth_required():
            await self.users.mark_authorized(user.id)
            user.is_authorized = True
            await self._send_reply(chat_id, self.reply_builder.build_auth_success())
            return
        if self.access.is_static_allowed(user.telegram_user_id, user.telegram_chat_id):
            await self.users.mark_authorized(user.id)
            user.is_authorized = True
            await self._send_reply(chat_id, self.reply_builder.build_auth_success())
            return
        _, _, code = text.partition(" ")
        if not code.strip():
            await self._send_reply(chat_id, self.reply_builder.build_auth_usage())
            return
        if self.access.verify_auth_code(code.strip()):
            await self.users.mark_authorized(user.id)
            user.is_authorized = True
            await self._send_reply(chat_id, self.reply_builder.build_auth_success())
            return
        await self._send_reply(chat_id, self.reply_builder.build_auth_invalid())

    async def _handle_cancel_command(self, chat_id: int, user) -> None:
        draft = await self.drafts.get_pending_by_user(user.id)
        if draft is not None:
            draft.status = DraftStatus.CANCELLED.value
        await self.conversations.clear(user.id)
        await self.session.flush()
        await self._send_reply(chat_id, self.reply_builder.build_cancel_success())


class _TelegramTextStreamer:
    def __init__(self, bot: TelegramBotClient, chat_id: int) -> None:
        self.bot = bot
        self.chat_id = chat_id
        self.message_id: int | None = None
        self.last_text: str | None = None
        self.started = False

    async def push(self, text: str) -> None:
        normalized = text.strip()
        if not normalized or normalized == self.last_text:
            return
        self.started = True
        if self.message_id is None:
            response = await self.bot.send_message(self.chat_id, normalized)
            self.message_id = self._extract_message_id(response)
            self.last_text = normalized
            return
        await self.bot.edit_message_text(self.chat_id, self.message_id, normalized)
        self.last_text = normalized

    async def finalize(self, reply: str | TelegramReply) -> None:
        final_text = reply.text if isinstance(reply, TelegramReply) else reply
        reply_markup = reply.reply_markup if isinstance(reply, TelegramReply) else None
        if final_text == self.last_text:
            return
        if self.message_id is None:
            await self.bot.send_message(self.chat_id, final_text, reply_markup)
            self.last_text = final_text
            return
        await self.bot.edit_message_text(self.chat_id, self.message_id, final_text, reply_markup)
        self.last_text = final_text

    @staticmethod
    def _extract_message_id(response: dict | None) -> int | None:
        if not isinstance(response, dict):
            return None
        result = response.get("result")
        if isinstance(result, dict):
            message_id = result.get("message_id")
            if isinstance(message_id, int):
                return message_id
        message_id = response.get("message_id")
        return message_id if isinstance(message_id, int) else None


class _TelegramStatusMessage:
    def __init__(self, bot: TelegramBotClient, chat_id: int) -> None:
        self.bot = bot
        self.chat_id = chat_id
        self.message_id: int | None = None
        self.last_text: str | None = None

    async def show(self, text: str) -> None:
        if self.message_id is not None:
            await self.update(text)
            return
        response = await self.bot.send_message(self.chat_id, text)
        self.message_id = _TelegramTextStreamer._extract_message_id(response)
        self.last_text = text

    async def update(self, text: str) -> None:
        if text == self.last_text:
            return
        if self.message_id is None:
            await self.show(text)
            return
        await self.bot.edit_message_text(self.chat_id, self.message_id, text)
        self.last_text = text

    async def delete(self) -> None:
        if self.message_id is None:
            return
        await self.bot.delete_message(self.chat_id, self.message_id)
        self.message_id = None
        self.last_text = None
