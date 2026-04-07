import uuid
from datetime import datetime

import pytest

from app.db.models.draft import Draft
from app.db.repositories.drafts import DraftRepository
from app.services.ingestion.draft_completion_service import DraftCompletionService


class FakeDraftRepository(DraftRepository):
    def __init__(self) -> None:
        self.session = None

    async def create(self, draft: Draft) -> Draft:
        return draft


def _draft() -> Draft:
    return Draft(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        raw_input_text="dos huevos",
        extracted_payload_json={"item_name": "huevos"},
        validated_payload_json={"item_name": "huevos"},
        missing_fields_json=["quantity", "expires_on"],
        last_prompt_key="quantity",
    )


@pytest.mark.asyncio
async def test_apply_answer_parses_partial_quantity_and_advances_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    service = DraftCompletionService(FakeDraftRepository())
    draft = _draft()

    async def fake_complete_draft_field(field_name: str, user_text: str, current_payload: dict) -> dict:
        raise AssertionError("Gemini should not be needed when the local parser already understood the quantity.")

    monkeypatch.setattr(service.gemini, "complete_draft_field", fake_complete_draft_field)

    result, understood = await service.apply_answer(draft, "dos huevos", datetime(2026, 4, 6))

    assert result.is_valid is False
    assert understood is True
    assert draft.extracted_payload_json["quantity"] == 2
    assert draft.extracted_payload_json["unit"] == "unidad"
    assert draft.last_prompt_key == "expires_on"
    assert draft.status == "pending"


@pytest.mark.asyncio
async def test_apply_answer_keeps_prompt_when_gemini_returns_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    service = DraftCompletionService(FakeDraftRepository())
    draft = _draft()

    async def fake_complete_draft_field(field_name: str, user_text: str, current_payload: dict) -> dict:
        return {}

    monkeypatch.setattr(service.gemini, "complete_draft_field", fake_complete_draft_field)

    result, understood = await service.apply_answer(draft, "no sé", datetime(2026, 4, 6))

    assert result.is_valid is False
    assert understood is False
    assert draft.last_prompt_key == "quantity"
    assert "quantity" in draft.missing_fields_json


@pytest.mark.asyncio
async def test_apply_answer_understands_container_as_unit(monkeypatch: pytest.MonkeyPatch) -> None:
    service = DraftCompletionService(FakeDraftRepository())
    draft = _draft()

    async def fake_complete_draft_field(field_name: str, user_text: str, current_payload: dict) -> dict:
        raise AssertionError("Gemini should not be needed when the local parser already understood the container.")

    monkeypatch.setattr(service.gemini, "complete_draft_field", fake_complete_draft_field)

    result, understood = await service.apply_answer(draft, "5 paquetes de papas", datetime(2026, 4, 6))

    assert result.is_valid is False
    assert understood is True
    assert draft.extracted_payload_json["item_name"] == "paquetes de papas"
    assert draft.extracted_payload_json["quantity"] == 5
    assert draft.extracted_payload_json["unit"] == "unidad"
    assert draft.last_prompt_key == "expires_on"


@pytest.mark.asyncio
async def test_apply_turn_keeps_draft_pending_even_when_payload_is_complete(monkeypatch: pytest.MonkeyPatch) -> None:
    service = DraftCompletionService(FakeDraftRepository())
    draft = Draft(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        raw_input_text="3 salchipapas",
        extracted_payload_json={"item_name": "salchipapas", "quantity": 3, "unit": "unidad"},
        validated_payload_json={"item_name": "salchipapas", "quantity": 3, "unit": "unidad"},
        missing_fields_json=["expires_on"],
        last_prompt_key="expires_on",
        status="pending",
    )

    async def fake_complete_draft_field(field_name: str, user_text: str, current_payload: dict) -> dict:
        raise AssertionError("Gemini should not be needed when the local parser already understood the answer.")

    monkeypatch.setattr(service.gemini, "complete_draft_field", fake_complete_draft_field)

    result, understood = await service.apply_answer(draft, "mañana", datetime(2026, 4, 6))

    assert result.is_valid is True
    assert understood is True
    assert draft.status == "pending"
