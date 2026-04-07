import logging

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session
from app.core.config import get_settings
from app.schemas.telegram import TelegramUpdate, TelegramWebhookResponse
from app.services.telegram.webhook_service import WebhookService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks/telegram", tags=["telegram"])


@router.post("", response_model=TelegramWebhookResponse)
async def telegram_webhook(
    update: TelegramUpdate,
    session: AsyncSession = Depends(db_session),
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> TelegramWebhookResponse:
    settings = get_settings()
    if settings.telegram_webhook_secret and (
        x_telegram_bot_api_secret_token != settings.telegram_webhook_secret
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="invalid webhook secret")
    try:
        await WebhookService(session).process_update(update)
    except Exception:
        logger.exception("Unhandled exception while acknowledging Telegram webhook update_id=%s", update.update_id)
    return TelegramWebhookResponse()
