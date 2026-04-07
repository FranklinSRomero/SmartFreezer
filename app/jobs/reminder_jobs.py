import logging
from datetime import UTC, datetime

from sqlalchemy.exc import ProgrammingError

from app.db.repositories.reminders import ReminderRepository
from app.db.repositories.users import UserRepository
from app.db.session import SessionLocal
from app.services.reminders.reminder_dispatcher import ReminderDispatcher

logger = logging.getLogger(__name__)


async def dispatch_due_reminders() -> None:
    async with SessionLocal() as session:
        reminders = ReminderRepository(session)
        users = UserRepository(session)
        dispatcher = ReminderDispatcher()
        try:
            due = await reminders.due(datetime.now(UTC))
        except ProgrammingError:
            logger.warning("Skipping reminder dispatch because database schema is not ready yet.")
            await session.rollback()
            return
        for reminder in due:
            user = await users.get_by_id(reminder.user_id)
            if user is None:
                continue
            await dispatcher.dispatch(reminder, user.telegram_chat_id)
        await session.commit()
