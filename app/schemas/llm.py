from pydantic import BaseModel


class ExtractedInventoryPayload(BaseModel):
    item_name: str | None = None
    quantity: float | None = None
    unit: str | None = None
    expires_on: str | None = None
    best_before_on: str | None = None
    frozen_on: str | None = None
    storage_location: str | None = None
    notes: str | None = None
