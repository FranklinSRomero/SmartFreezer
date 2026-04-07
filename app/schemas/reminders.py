from datetime import datetime
from uuid import UUID

from app.schemas.common import TimestampedModel


class ReminderResponse(TimestampedModel):
    user_id: UUID
    inventory_lot_id: UUID
    kind: str
    remind_at: datetime
    status: str
    delivery_attempts: int
    sent_at: datetime | None
    payload_json: dict
