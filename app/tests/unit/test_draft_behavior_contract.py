from datetime import datetime
from types import SimpleNamespace

import pytest

from app.db.models.draft import Draft
from app.services.ingestion.draft_completion_service import DraftCompletionService
from app.services.ingestion.text_ingestion_service import TextIngestionService
from app.services.telegram.reply_payload import TelegramReply


@pytest.mark.asyncio
async def test_completed_draft_should_wait_for_user_confirmation_before_persisting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_flush():
        return None

    session = SimpleNamespace(flush=fake_flush)
    service = TextIngestionService(session)
    user = SimpleNamespace(id=123, timezone="America/Bogota")
    draft = Draft(
        user_id=user.id,
        raw_input_text="2 huevos",
        extracted_payload_json={"item_name": "huevos", "quantity": 2, "unit": "unidad", "expires_on": "2026-04-10"},
        validated_payload_json={"item_name": "huevos", "quantity": 2, "unit": "unidad", "expires_on": "2026-04-10"},
        missing_fields_json=[],
        last_prompt_key=None,
        status="pending",
    )
    draft.id = "draft-id"

    async def fake_get_or_create(user_id):
        return SimpleNamespace(active_draft_id="draft-id")

    async def fake_get_by_id(draft_id):
        return draft

    persisted = {"called": False}
    called = {"mark_waiting_confirmation": False}

    async def fake_create_lot(*args, **kwargs):
        persisted["called"] = True
        return SimpleNamespace(item_name="huevos", quantity=2, unit="unidad", expires_on=None)

    async def fake_mark_waiting_confirmation(_user_id, _draft_id, doubtful_fields=None):
        called["mark_waiting_confirmation"] = True

    monkeypatch.setattr(service.conversations, "get_or_create", fake_get_or_create)
    monkeypatch.setattr(service.drafts, "get_by_id", fake_get_by_id)
    monkeypatch.setattr(service.inventory, "create_lot", fake_create_lot)
    monkeypatch.setattr(service.conversations, "mark_waiting_confirmation", fake_mark_waiting_confirmation)

    reply = await service.process(user, "sí")

    assert persisted["called"] is False
    assert isinstance(reply, TelegramReply)
    assert "confirm" in reply.text.lower()
    assert reply.reply_markup is not None
    assert called["mark_waiting_confirmation"] is True


@pytest.mark.asyncio
async def test_active_draft_should_not_consume_query_as_an_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = SimpleNamespace()
    service = TextIngestionService(session)
    user = SimpleNamespace(id=123, timezone="America/Bogota")
    draft = Draft(
        user_id=user.id,
        raw_input_text="2 huevos",
        extracted_payload_json={"item_name": "huevos"},
        validated_payload_json={"item_name": "huevos"},
        missing_fields_json=["quantity"],
        last_prompt_key="quantity",
        status="pending",
    )
    draft.id = "draft-id"

    async def fake_get_or_create(user_id):
        return SimpleNamespace(active_draft_id="draft-id")

    async def fake_get_by_id(draft_id):
        return draft

    async def fake_classify_text_intent(text: str) -> str:
        return "query_inventory"

    async def fake_handle_intent(intent: str, user_obj) -> str | None:
        return "Inventario actual:\n- huevos"

    monkeypatch.setattr(service.conversations, "get_or_create", fake_get_or_create)
    monkeypatch.setattr(service.drafts, "get_by_id", fake_get_by_id)
    monkeypatch.setattr(service.gemini, "classify_text_intent", fake_classify_text_intent)
    monkeypatch.setattr(service.queries, "handle_intent", fake_handle_intent)

    reply = await service.process(user, "¿qué tengo?")

    assert isinstance(reply, TelegramReply)
    assert "Inventario actual" in reply.text
    assert draft.last_prompt_key == "quantity"


@pytest.mark.asyncio
async def test_draft_completion_should_infer_unit_for_eggs_like_items(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    draft = Draft(
        user_id="user-id",
        raw_input_text="dos huevos",
        extracted_payload_json={"item_name": "huevos"},
        validated_payload_json={"item_name": "huevos"},
        missing_fields_json=["quantity", "unit"],
        last_prompt_key="quantity",
        status="pending",
    )
    draft.id = "draft-id"
    service = DraftCompletionService(drafts=SimpleNamespace())

    async def fake_complete_draft_field(field_name: str, user_text: str, current_payload: dict) -> dict:
        return {"quantity": 2}

    monkeypatch.setattr(service.gemini, "complete_draft_field", fake_complete_draft_field)

    result, understood = await service.apply_answer(draft, "dos huevos", datetime(2026, 4, 6))

    assert understood is True
    assert result.is_valid is False
    assert draft.extracted_payload_json["unit"] == "unidad"


@pytest.mark.asyncio
async def test_completed_draft_returns_confirmation_buttons_before_persisting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = SimpleNamespace(flush=lambda: None)
    service = TextIngestionService(session)
    user = SimpleNamespace(id=123, timezone="America/Bogota")
    draft = Draft(
        user_id=user.id,
        raw_input_text="2 huevos",
        extracted_payload_json={"item_name": "huevos", "quantity": 2, "unit": "unidad", "expires_on": "2026-04-10"},
        validated_payload_json={"item_name": "huevos", "quantity": 2, "unit": "unidad", "expires_on": "2026-04-10"},
        missing_fields_json=[],
        last_prompt_key=None,
        status="pending",
    )
    draft.id = "draft-id"

    async def fake_get_or_create(user_id):
        return SimpleNamespace(active_draft_id="draft-id")

    async def fake_get_by_id(draft_id):
        return draft

    called = {"mark_waiting_confirmation": False}

    async def fake_mark_waiting_confirmation(user_id, draft_id, doubtful_fields=None):
        called["mark_waiting_confirmation"] = True

    async def fake_flush():
        return None

    service.session.flush = fake_flush
    monkeypatch.setattr(service.conversations, "get_or_create", fake_get_or_create)
    monkeypatch.setattr(service.drafts, "get_by_id", fake_get_by_id)
    monkeypatch.setattr(service.conversations, "mark_waiting_confirmation", fake_mark_waiting_confirmation)

    reply = await service.process(user, "sí")

    assert isinstance(reply, TelegramReply)
    assert "confirmo" in reply.text.lower()
    assert called["mark_waiting_confirmation"] is True
    assert reply.reply_markup is not None
    assert reply.reply_markup["keyboard"][0][0]["text"] == "Sí"
    assert reply.reply_markup["keyboard"][0][1]["text"] == "Corregir"


@pytest.mark.asyncio
async def test_unit_prompt_uses_keyboard_options(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_flush():
        return None

    session = SimpleNamespace(flush=fake_flush)
    service = TextIngestionService(session)
    user = SimpleNamespace(id=123, timezone="America/Bogota")
    draft = Draft(
        user_id=user.id,
        raw_input_text="2 huevos",
        extracted_payload_json={"item_name": "huevos", "quantity": 2},
        validated_payload_json={"item_name": "huevos", "quantity": 2},
        missing_fields_json=["unit"],
        last_prompt_key="unit",
        status="pending",
    )
    draft.id = "draft-id"

    async def fake_get_or_create(user_id):
        return SimpleNamespace(active_draft_id="draft-id", state="awaiting_draft_field", context_json={})

    async def fake_get_by_id(draft_id):
        return draft

    async def fake_classify_text_intent(text: str) -> str:
        return "unknown"

    async def fake_apply_turn(draft_obj, text: str, now, expected_field: str | None = None):
        return SimpleNamespace(
            validated=SimpleNamespace(is_valid=False),
            understood=False,
            turn_type="unknown",
            changed_fields=[],
            doubtful_fields=[],
            explicit_fields=[],
        )

    async def fake_set_retry_count(_user_id, _retry_count):
        return None

    monkeypatch.setattr(service.conversations, "get_or_create", fake_get_or_create)
    monkeypatch.setattr(service.drafts, "get_by_id", fake_get_by_id)
    monkeypatch.setattr(service.gemini, "classify_text_intent", fake_classify_text_intent)
    monkeypatch.setattr(service.draft_completion, "apply_turn", fake_apply_turn)
    monkeypatch.setattr(service.conversations, "set_retry_count", fake_set_retry_count)

    reply = await service.process(user, "no entendí")

    assert isinstance(reply, TelegramReply)
    assert reply.reply_markup is not None
    assert reply.reply_markup["keyboard"][0][0]["text"] == "unidad"


@pytest.mark.asyncio
async def test_confirmation_turn_can_apply_structured_correction_in_one_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_flush():
        return None

    session = SimpleNamespace(flush=fake_flush)
    service = TextIngestionService(session)
    user = SimpleNamespace(id=123, timezone="America/Bogota")
    draft = Draft(
        user_id=user.id,
        raw_input_text="2 huevos",
        extracted_payload_json={"item_name": "huevos", "quantity": 2, "unit": "unidad", "expires_on": "2026-04-10"},
        validated_payload_json={"item_name": "huevos", "quantity": 2, "unit": "unidad", "expires_on": "2026-04-10"},
        missing_fields_json=[],
        last_prompt_key=None,
        status="pending",
    )
    draft.id = "draft-id"

    async def fake_get_or_create(_user_id):
        return SimpleNamespace(active_draft_id="draft-id", state="awaiting_confirmation", context_json={})

    async def fake_get_by_id(_draft_id):
        return draft

    async def fake_classify_text_intent(_text: str) -> str:
        return "register_inventory"

    async def fake_handle_intent(_intent: str, _user_obj) -> None:
        return None

    async def fake_apply_turn(draft_obj, text: str, now, forced_turn_type: str | None = None):
        draft_obj.extracted_payload_json = {
            "item_name": "huevos",
            "quantity": 12,
            "unit": "unidad",
            "expires_on": "2026-04-11",
        }
        draft_obj.validated_payload_json = dict(draft_obj.extracted_payload_json)
        draft_obj.missing_fields_json = []
        draft_obj.last_prompt_key = None
        validated = SimpleNamespace(
            is_valid=True,
            payload={
                "item_name": "huevos",
                "quantity": 12,
                "unit": "unidad",
                "expires_on": datetime(2026, 4, 11),
            },
        )
        return SimpleNamespace(
            validated=validated,
            understood=True,
            turn_type="correction",
            changed_fields=["quantity", "expires_on"],
            doubtful_fields=[],
            explicit_fields=["quantity", "expires_on"],
        )

    called = {"mark_waiting_confirmation": False}

    async def fake_mark_waiting_confirmation(_user_id, _draft_id, doubtful_fields=None):
        called["mark_waiting_confirmation"] = True

    monkeypatch.setattr(service.conversations, "get_or_create", fake_get_or_create)
    monkeypatch.setattr(service.drafts, "get_by_id", fake_get_by_id)
    monkeypatch.setattr(service.gemini, "classify_text_intent", fake_classify_text_intent)
    monkeypatch.setattr(service.queries, "handle_intent", fake_handle_intent)
    monkeypatch.setattr(service.draft_completion, "apply_turn", fake_apply_turn)
    monkeypatch.setattr(service.conversations, "mark_waiting_confirmation", fake_mark_waiting_confirmation)

    reply = await service.process(user, "no, eran 12 huevos y vencen el viernes")

    assert isinstance(reply, TelegramReply)
    assert "12 unidades de huevos" in reply.text
    assert "confirmo" in reply.text.lower()
    assert called["mark_waiting_confirmation"] is True


@pytest.mark.asyncio
async def test_single_doubtful_unit_uses_unit_keyboard_in_confirmation(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_flush():
        return None

    session = SimpleNamespace(flush=fake_flush)
    service = TextIngestionService(session)
    user = SimpleNamespace(id=123, timezone="America/Bogota")
    draft = Draft(
        user_id=user.id,
        raw_input_text="30 huevos en un mes",
        extracted_payload_json={"item_name": "huevos", "quantity": 30, "expires_on": "en un mes"},
        validated_payload_json={"item_name": "huevos", "quantity": 30, "unit": "unidad", "expires_on": "2026-05-06"},
        missing_fields_json=[],
        last_prompt_key=None,
        status="pending",
    )
    draft.id = "draft-id"

    async def fake_get_or_create(_user_id):
        return SimpleNamespace(active_draft_id="draft-id")

    async def fake_get_by_id(_draft_id):
        return draft

    async def fake_mark_waiting_confirmation(_user_id, _draft_id, doubtful_fields=None):
        return None

    monkeypatch.setattr(service.conversations, "get_or_create", fake_get_or_create)
    monkeypatch.setattr(service.drafts, "get_by_id", fake_get_by_id)
    monkeypatch.setattr(service.conversations, "mark_waiting_confirmation", fake_mark_waiting_confirmation)

    reply = await service.process(user, "sí")

    assert isinstance(reply, TelegramReply)
    assert "unidad" in reply.text.lower()
    assert reply.reply_markup is not None
    assert reply.reply_markup["keyboard"][0][0]["text"] == "unidad"


@pytest.mark.asyncio
async def test_stray_confirmation_recovers_pending_draft_and_persists(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_flush():
        return None

    session = SimpleNamespace(flush=fake_flush)
    service = TextIngestionService(session)
    user = SimpleNamespace(id=123, timezone="America/Bogota")
    draft = Draft(
        user_id=user.id,
        raw_input_text="4 paquetes de papas",
        extracted_payload_json={
            "item_name": "paquetes de papas",
            "quantity": 4,
            "expires_on": "2026-04-15",
        },
        validated_payload_json={
            "item_name": "paquetes de papas",
            "quantity": 4,
            "unit": "unidad",
            "expires_on": "2026-04-15",
        },
        missing_fields_json=[],
        last_prompt_key=None,
        status="pending",
    )
    draft.id = "draft-id"

    async def fake_get_or_create(_user_id):
        return SimpleNamespace(active_draft_id=None, state="idle", context_json={})

    async def fake_get_pending_by_user(_user_id):
        return draft

    persisted = {"called": False}
    cleared = {"called": False}

    async def fake_create_lot(*_args, **_kwargs):
        persisted["called"] = True
        return SimpleNamespace(
            item_name="paquetes de papas",
            quantity=4,
            unit="unidad",
            expires_on=datetime(2026, 4, 15),
        )

    async def fake_clear(_user_id):
        cleared["called"] = True

    async def fake_mark_waiting_confirmation(_user_id, _draft_id, doubtful_fields=None):
        return None

    async def fake_classify_text_intent(_text: str) -> str:
        return "register_inventory"

    monkeypatch.setattr(service.conversations, "get_or_create", fake_get_or_create)
    monkeypatch.setattr(service.drafts, "get_pending_by_user", fake_get_pending_by_user)
    monkeypatch.setattr(service.inventory, "create_lot", fake_create_lot)
    monkeypatch.setattr(service.conversations, "clear", fake_clear)
    monkeypatch.setattr(service.conversations, "mark_waiting_confirmation", fake_mark_waiting_confirmation)
    monkeypatch.setattr(service.gemini, "classify_text_intent", fake_classify_text_intent)

    reply = await service.process(user, "sí")

    assert isinstance(reply, TelegramReply)
    assert persisted["called"] is True
    assert cleared["called"] is True
    assert "Registré 4 paquetes de papas" in reply.text


@pytest.mark.asyncio
async def test_stray_confirmation_without_pending_draft_does_not_start_new_registration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_flush():
        return None

    service = TextIngestionService(session=SimpleNamespace(flush=fake_flush))
    user = SimpleNamespace(id=123, timezone="America/Bogota")

    async def fake_get_or_create(_user_id):
        return SimpleNamespace(active_draft_id=None, state="idle", context_json={})

    async def fake_get_pending_by_user(_user_id):
        return None

    async def fake_classify_text_intent(_text: str) -> str:
        raise AssertionError("A stray confirmation should not be classified as a new inventory request.")

    monkeypatch.setattr(service.conversations, "get_or_create", fake_get_or_create)
    monkeypatch.setattr(service.drafts, "get_pending_by_user", fake_get_pending_by_user)
    monkeypatch.setattr(service.gemini, "classify_text_intent", fake_classify_text_intent)

    reply = await service.process(user, "sí")

    assert isinstance(reply, TelegramReply)
    assert "No tengo un registro pendiente por confirmar" in reply.text
    assert reply.reply_markup == {"remove_keyboard": True}
