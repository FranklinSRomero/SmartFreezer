import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.event_log import EventLog
from app.db.repositories.event_logs import EventLogRepository
from app.services.ingestion.message_router import MessageRouter
from app.services.support.idempotency_service import IdempotencyService
from app.services.telegram.update_parser import TelegramUpdateParser

logger = logging.getLogger(__name__)


class WebhookService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.event_logs = EventLogRepository(session)
        self.idempotency = IdempotencyService(self.event_logs)
        self.parser = TelegramUpdateParser()
        self.router = MessageRouter(session)

    async def process_update(self, update) -> None:
        if await self.idempotency.has_processed_update(update.update_id):
            logger.info("Skipping duplicate Telegram update update_id=%s", update.update_id)
            return

        event_log = EventLog(
            telegram_update_id=update.update_id,
            event_type="telegram_update",
            status="processing",
            payload_json=update.model_dump(mode="json"),
        )
        await self.event_logs.create(event_log)

        parsed = self.parser.parse(update)
        if parsed is None:
            logger.info("Ignoring Telegram update with no supported message update_id=%s", update.update_id)
            event_log.status = "ignored"
            await self.session.commit()
            return

        logger.info(
            "Processing Telegram update update_id=%s kind=%s chat_id=%s",
            update.update_id,
            parsed.kind,
            parsed.message.chat.id,
        )

        try:
            await self.router.route(parsed)
            event_log.status = "processed"
            await self.session.commit()
        except Exception as exc:
            await self.session.rollback()
            failed_event_log = EventLog(
                telegram_update_id=update.update_id,
                event_type="telegram_update",
                status="failed",
                payload_json=update.model_dump(mode="json"),
                error_message=str(exc),
            )
            try:
                await self.event_logs.create(failed_event_log)
                await self.session.commit()
            except Exception:
                await self.session.rollback()
            logger.exception("Failed to process Telegram update update_id=%s", update.update_id)
