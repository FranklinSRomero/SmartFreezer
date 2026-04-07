from datetime import date
from uuid import UUID

from app.schemas.common import TimestampedModel


class InventoryLotResponse(TimestampedModel):
    user_id: UUID
    item_name: str
    canonical_item_name: str
    quantity: float
    unit: str
    expires_on: date | None
    best_before_on: date | None
    frozen_on: date | None
    notes: str | None
    status: str
