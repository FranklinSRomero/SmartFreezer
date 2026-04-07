from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.schemas.telegram import TelegramChat, TelegramMessage, TelegramUpdate, TelegramUser
from app.services.ingestion.message_router import MessageRouter
from app.services.ingestion.text_ingestion_service import TextIngestionService
from app.services.telegram.reply_payload import TelegramReply
from app.services.telegram.update_parser import TelegramUpdateParser


@pytest.mark.asyncio
async def test_message_router_passes_reply_markup_to_telegram(monkeypatch: pytest.MonkeyPatch) -> None:
    router = MessageRouter(session=SimpleNamespace())
    sent: list[tuple[int, str, dict | None]] = []

    async def fake_create_or_update(**_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=99,
            telegram_chat_id=99,
            is_authorized=True,
        )

    async def fake_send_chat_action(chat_id: int, action: str = "typing") -> None:
        return None

    async def fake_send_message(chat_id: int, text: str, reply_markup: dict | None = None) -> None:
        sent.append((chat_id, text, reply_markup))

    async def fake_process(_user, _text: str) -> TelegramReply:
        return TelegramReply(
            text="¿Confirmo?",
            reply_markup={"keyboard": [[{"text": "Sí"}, {"text": "Corregir"}, {"text": "Cancelar"}]]},
        )

    monkeypatch.setattr(router.users, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(router.bot, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(router.bot, "send_message", fake_send_message)
    monkeypatch.setattr(router.text_ingestion, "process", fake_process)

    update = TelegramUpdate(
        update_id=9,
        message=TelegramMessage(
            message_id=9,
            from_=TelegramUser(id=99, language_code="es"),
            chat=TelegramChat(id=99, type="private"),
            text="sí",
        ),
    )
    parsed = TelegramUpdateParser().parse(update)
    assert parsed is not None

    await router.route(parsed)

    assert sent == [
        (
            99,
            "¿Confirmo?",
            {"keyboard": [[{"text": "Sí"}, {"text": "Corregir"}, {"text": "Cancelar"}]]},
        )
    ]


@pytest.mark.asyncio
async def test_text_ingestion_returns_unit_keyboard_when_unit_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    async def flush() -> None:
        return None

    service = TextIngestionService(session=SimpleNamespace(flush=flush))
    user = SimpleNamespace(id=123, timezone="America/Bogota")

    async def fake_get_or_create(_user_id):
        return SimpleNamespace(active_draft_id=None)

    async def fake_classify_text_intent(_text: str) -> str:
        return "register_inventory"

    async def fake_handle_intent(_intent: str, _user_obj) -> None:
        return None

    async def fake_extract_inventory(_text: str) -> dict:
        return {
            "item_name": "carne",
            "quantity": 1,
            "unit": None,
            "expires_on": "mañana",
            "best_before_on": None,
            "frozen_on": None,
            "notes": None,
        }

    async def fake_create_draft(_user_id, _raw_input_text: str, _extracted_payload: dict, _now):
        return SimpleNamespace(id="draft-1", last_prompt_key="unit")

    async def fake_mark_waiting_for_draft(_user_id, _draft_id, _last_prompt_key) -> None:
        return None

    monkeypatch.setattr(service.conversations, "get_or_create", fake_get_or_create)
    monkeypatch.setattr(service.gemini, "classify_text_intent", fake_classify_text_intent)
    monkeypatch.setattr(service.queries, "handle_intent", fake_handle_intent)
    monkeypatch.setattr(service.gemini, "extract_inventory", fake_extract_inventory)
    monkeypatch.setattr(service.draft_completion, "create_draft", fake_create_draft)
    monkeypatch.setattr(service.conversations, "mark_waiting_for_draft", fake_mark_waiting_for_draft)

    reply = await service.process(user, "Guarda carne para mañana")

    assert isinstance(reply, TelegramReply)
    assert reply.text.startswith("¿En qué unidad")
    assert reply.reply_markup is not None
    assert reply.reply_markup["keyboard"][0][0]["text"] == "unidad"


@pytest.mark.asyncio
async def test_text_ingestion_autopersists_when_container_makes_unit_explicit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def flush() -> None:
        return None

    service = TextIngestionService(session=SimpleNamespace(flush=flush))
    user = SimpleNamespace(id=123, timezone="America/Bogota")

    async def fake_get_or_create(_user_id):
        return SimpleNamespace(active_draft_id=None)

    async def fake_classify_text_intent(_text: str) -> str:
        return "register_inventory"

    async def fake_handle_intent(_intent: str, _user_obj) -> None:
        return None

    async def fake_extract_inventory(_text: str) -> dict:
        return {
            "item_name": "paquetes de papas",
            "quantity": 5,
            "unit": None,
            "expires_on": "mañana",
            "best_before_on": None,
            "frozen_on": None,
            "notes": None,
        }

    created_payload: dict[str, object] = {}

    async def fake_create_lot(_user_id, payload: dict, _timezone: str):
        created_payload.update(payload)
        return SimpleNamespace(
            item_name=payload["item_name"],
            quantity=payload["quantity"],
            unit=payload["unit"],
            expires_on=payload["expires_on"],
        )

    async def fake_clear(_user_id) -> None:
        return None

    monkeypatch.setattr(service.conversations, "get_or_create", fake_get_or_create)
    monkeypatch.setattr(service.gemini, "classify_text_intent", fake_classify_text_intent)
    monkeypatch.setattr(service.queries, "handle_intent", fake_handle_intent)
    monkeypatch.setattr(service.gemini, "extract_inventory", fake_extract_inventory)
    monkeypatch.setattr(service.inventory, "create_lot", fake_create_lot)
    monkeypatch.setattr(service.conversations, "clear", fake_clear)

    reply = await service.process(user, "Guarda 5 paquetes de papas que vencen mañana")

    assert isinstance(reply, TelegramReply)
    assert "Registré" in reply.text
    assert created_payload["item_name"] == "paquetes de papas"
    assert created_payload["unit"] == "unidad"
