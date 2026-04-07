from app.db.repositories.event_logs import EventLogRepository


class IdempotencyService:
    def __init__(self, event_logs: EventLogRepository) -> None:
        self.event_logs = event_logs

    async def has_processed_update(self, update_id: int) -> bool:
        return await self.event_logs.get_by_update_id(update_id) is not None
