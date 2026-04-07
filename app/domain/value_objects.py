from dataclasses import dataclass
from datetime import date


@dataclass(slots=True)
class InventoryCandidate:
    item_name: str | None = None
    quantity: float | None = None
    unit: str | None = None
    expires_on: date | None = None
    best_before_on: date | None = None
    frozen_on: date | None = None
    storage_location: str | None = None
    notes: str | None = None
