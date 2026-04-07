from datetime import datetime

from app.domain.rules.dates import resolve_expiry_date
from app.domain.rules.quantities import extract_quantity, infer_unit_from_item, normalize_unit
from app.domain.value_objects import InventoryCandidate


class NormalizationService:
    def normalize(self, payload: dict, now: datetime) -> InventoryCandidate:
        raw_unit = payload.get("unit")
        normalized_unit = normalize_unit(raw_unit)
        if normalized_unit is None and raw_unit in (None, "", []):
            normalized_unit = infer_unit_from_item(payload.get("item_name"))

        raw_quantity = payload.get("quantity")
        normalized_quantity = raw_quantity if isinstance(raw_quantity, (int, float)) else None
        if normalized_quantity is None and raw_quantity not in (None, "", []):
            normalized_quantity = extract_quantity(str(raw_quantity))
        if normalized_quantity is None:
            normalized_quantity = extract_quantity(payload.get("notes"))

        expires_on = resolve_expiry_date(payload.get("expires_on"), now)

        best_before_on = resolve_expiry_date(payload.get("best_before_on"), now)
        frozen_on = resolve_expiry_date(payload.get("frozen_on"), now)

        return InventoryCandidate(
            item_name=payload.get("item_name"),
            quantity=normalized_quantity,
            unit=normalized_unit,
            expires_on=expires_on,
            best_before_on=best_before_on,
            frozen_on=frozen_on,
            storage_location=payload.get("storage_location"),
            notes=payload.get("notes"),
        )
