from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.inventory_lot import InventoryLot
from app.db.models.reminder import Reminder
from app.domain.enums import InventoryLotStatus
from app.domain.enums import ReminderStatus


class ReminderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_many(self, reminders: list[Reminder]) -> list[Reminder]:
        self.session.add_all(reminders)
        await self.session.flush()
        return reminders

    async def list_all(self) -> list[Reminder]:
        result = await self.session.execute(
            select(Reminder).order_by(Reminder.remind_at.asc(), Reminder.created_at.desc())
        )
        return list(result.scalars().all())

    async def due(self, now: datetime) -> list[Reminder]:
        result = await self.session.execute(
            select(Reminder).where(
                Reminder.status == ReminderStatus.SCHEDULED.value,
                Reminder.remind_at <= now,
            )
        )
        return list(result.scalars().all())

    async def upcoming_by_user(self, user_id, now: datetime, limit: int = 5) -> list[Reminder]:
        result = await self.session.execute(
            select(Reminder)
            .options(selectinload(Reminder.inventory_lot))
            .where(
                Reminder.user_id == user_id,
                Reminder.status == ReminderStatus.SCHEDULED.value,
                Reminder.remind_at >= now,
                Reminder.inventory_lot.has(InventoryLot.status == InventoryLotStatus.ACTIVE.value),
            )
            .order_by(Reminder.remind_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_upcoming_by_user(self, user_id, now: datetime, limit: int = 5) -> list[Reminder]:
        result = await self.session.execute(
            select(Reminder)
            .options(selectinload(Reminder.inventory_lot))
            .where(
                Reminder.user_id == user_id,
                Reminder.status == ReminderStatus.SCHEDULED.value,
                Reminder.remind_at >= now,
                Reminder.inventory_lot.has(InventoryLot.status == InventoryLotStatus.ACTIVE.value),
            )
            .order_by(Reminder.remind_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())
