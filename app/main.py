import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import drafts, health, inventory, recommendations, reminders, telegram
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.jobs.scheduler import scheduler_registry
from app.services.telegram.access_control import TelegramAccessControl
from app.services.telegram.bot_client import TelegramBotClient

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    access = TelegramAccessControl()
    logger.info("Telegram auth mode: %s", access.auth_mode())
    warning = access.config_warning()
    if warning:
        logger.warning(warning)
    try:
        await TelegramBotClient().set_my_commands()
        logger.info("Telegram bot commands registered at startup.")
    except Exception:
        logger.exception("Failed to register Telegram bot commands at startup.")
    scheduler_registry.start()
    try:
        yield
    finally:
        scheduler_registry.shutdown()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    application = FastAPI(title=settings.app_name, lifespan=lifespan)
    application.include_router(health.router)
    application.include_router(telegram.router)
    if settings.enable_dev_routes:
        application.include_router(drafts.router)
        application.include_router(inventory.router)
        application.include_router(reminders.router)
        application.include_router(recommendations.router)
    return application


app = create_app()
