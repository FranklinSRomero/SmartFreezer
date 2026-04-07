from datetime import datetime

from app.services.ingestion.normalization_service import NormalizationService
from app.services.ingestion.validation_service import ValidationService


def test_validation_requires_expiry_or_best_before() -> None:
    service = ValidationService()
    candidate = NormalizationService().normalize(
        {"item_name": "pollo", "quantity": 2, "unit": "kg", "expires_on": None},
        datetime(2026, 4, 6),
    )
    result = service.validate(candidate)
    assert result.is_valid is False
    assert result.missing_fields == ["expires_on"]


def test_validation_accepts_relative_date_and_normalizes_unit() -> None:
    service = ValidationService()
    candidate = NormalizationService().normalize(
        {"item_name": "pollo", "quantity": 2, "unit": "kilos", "expires_on": "mañana"},
        datetime(2026, 4, 6),
    )
    result = service.validate(candidate)
    assert result.is_valid is True
    assert result.payload["unit"] == "kg"
    assert result.payload["expires_on"].isoformat() == "2026-04-07"


def test_validation_repairs_past_llm_iso_date_into_next_valid_occurrence() -> None:
    service = ValidationService()
    candidate = NormalizationService().normalize(
        {"item_name": "gomitas", "quantity": 3, "unit": "unidad", "expires_on": "2024-04-20"},
        datetime(2026, 4, 7),
    )
    result = service.validate(candidate)

    assert result.is_valid is True
    assert result.payload["expires_on"].isoformat() == "2026-04-20"


def test_validation_rejects_invalid_unit_text() -> None:
    service = ValidationService()
    candidate = NormalizationService().normalize(
        {
            "item_name": "huevos",
            "quantity": 30,
            "unit": "me compré una cubeta de huevos que tiene 30 huevos",
            "expires_on": "mañana",
        },
        datetime(2026, 4, 6),
    )
    result = service.validate(candidate)

    assert result.is_valid is False
    assert "unit" in result.missing_fields
