from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.event_log import EventLog


class EventLogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_update_id(self, update_id: int) -> EventLog | None:
        result = await self.session.execute(
            select(EventLog).where(EventLog.telegram_update_id == update_id)
        )
        return result.scalar_one_or_none()

    async def create(self, event_log: EventLog) -> EventLog:
        self.session.add(event_log)
        await self.session.flush()
        return event_log
