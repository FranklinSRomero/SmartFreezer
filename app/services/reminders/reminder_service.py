from datetime import datetime, time
from zoneinfo import ZoneInfo

from app.db.models.reminder import Reminder
from app.db.repositories.reminders import ReminderRepository
from app.domain.enums import ReminderKind
from app.domain.rules.reminder_policy import build_reminder_schedule


class ReminderService:
    def __init__(self, reminders: ReminderRepository) -> None:
        self.reminders = reminders

    async def create_for_lot(self, user_id, lot, timezone_name: str) -> list[Reminder]:
        if not lot.expires_on:
            return []
        expiry_datetime = datetime.combine(lot.expires_on, time(hour=9), tzinfo=ZoneInfo(timezone_name))
        schedule = build_reminder_schedule(expiry_datetime)
        reminders = [
            Reminder(
                user_id=user_id,
                inventory_lot_id=lot.id,
                kind=ReminderKind.EXPIRY_WARNING.value,
                remind_at=schedule[0],
                payload_json={"item_name": lot.item_name},
            ),
            Reminder(
                user_id=user_id,
                inventory_lot_id=lot.id,
                kind=ReminderKind.EXPIRY_DUE.value,
                remind_at=schedule[1],
                payload_json={"item_name": lot.item_name},
            ),
        ]
        return await self.reminders.create_many(reminders)
