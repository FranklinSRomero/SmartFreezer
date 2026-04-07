from app.domain.rules.dates import validate_date_order
from app.domain.rules.quantities import validate_quantity, validate_unit
from app.domain.value_objects import InventoryCandidate


class ValidationResult:
    def __init__(self, is_valid: bool, missing_fields: list[str], payload: dict) -> None:
        self.is_valid = is_valid
        self.missing_fields = missing_fields
        self.payload = payload


class ValidationService:
    def validate(self, candidate: InventoryCandidate) -> ValidationResult:
        missing_fields: list[str] = []
        if not candidate.item_name:
            missing_fields.append("item_name")
        if not validate_quantity(candidate.quantity):
            missing_fields.append("quantity")
        if not validate_unit(candidate.unit):
            missing_fields.append("unit")
        if not (candidate.expires_on or candidate.best_before_on):
            missing_fields.append("expires_on")
        if not validate_date_order(candidate.expires_on, candidate.best_before_on, candidate.frozen_on):
            return ValidationResult(False, ["expires_on"], {})

        payload = {
            "item_name": candidate.item_name,
            "canonical_item_name": (candidate.item_name or "").strip().lower(),
            "quantity": candidate.quantity,
            "unit": candidate.unit,
            "expires_on": candidate.expires_on,
            "best_before_on": candidate.best_before_on,
            "frozen_on": candidate.frozen_on,
            "storage_location": candidate.storage_location,
            "notes": candidate.notes,
        }
        return ValidationResult(is_valid=not missing_fields, missing_fields=missing_fields, payload=payload)
