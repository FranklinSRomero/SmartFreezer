from datetime import date
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.db.repositories.drafts import DraftRepository
from app.db.repositories.inventory import InventoryRepository
from app.db.repositories.users import UserRepository
from app.schemas.telegram import TelegramChat, TelegramMessage, TelegramUpdate, TelegramUser, TelegramVoice
from app.services.ingestion.audio_ingestion_service import AudioIngestionService
from app.services.ingestion.message_router import MessageRouter
from app.services.ingestion.text_ingestion_service import TextIngestionService
from app.services.recommendations.recommendation_service import RecommendationService
from app.services.telegram.bot_client import TelegramBotClient
from app.services.telegram.update_parser import TelegramUpdateParser


@pytest.mark.asyncio
async def test_message_router_inventory_command_sends_typing_and_summary(monkeypatch) -> None:
    session = SimpleNamespace()
    router = MessageRouter(session)
    calls: list[tuple[str, str | dict | None]] = []

    async def fake_send_chat_action(self, chat_id: int, action: str = "typing") -> None:
        calls.append(("action", action))

    async def fake_send_message(self, chat_id: int, text: str, reply_markup: dict | None = None):
        calls.append(("message", text))
        return {"result": {"message_id": 10}}

    async def fake_delete_message(self, chat_id: int, message_id: int):
        calls.append(("delete", str(message_id)))
        return {"ok": True}

    async def fake_create_or_update(*_args, **_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=99,
            telegram_chat_id=99,
            is_authorized=True,
        )

    async def fake_list_active_by_user(*_args, **_kwargs):
        return [SimpleNamespace(item_name="pollo", quantity=2, unit="kg", expires_on=date(2026, 4, 8))]

    monkeypatch.setattr(TelegramBotClient, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(TelegramBotClient, "send_message", fake_send_message)
    monkeypatch.setattr(UserRepository, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(InventoryRepository, "list_active_by_user", fake_list_active_by_user)

    update = TelegramUpdate(
        update_id=1,
        message=TelegramMessage(
            message_id=1,
            from_=TelegramUser(id=99, language_code="es"),
            chat=TelegramChat(id=99, type="private"),
            text="/inventario",
        ),
    )
    parsed = TelegramUpdateParser().parse(update)
    assert parsed is not None

    await router.route(parsed)

    assert calls[0] == ("action", "typing")
    assert calls[1][0] == "message"
    assert "pollo" in calls[1][1]


@pytest.mark.asyncio
async def test_message_router_drafts_command_sends_typing_and_summary(monkeypatch) -> None:
    session = SimpleNamespace()
    router = MessageRouter(session)
    calls: list[tuple[str, str | dict | None]] = []

    async def fake_send_chat_action(self, chat_id: int, action: str = "typing") -> None:
        calls.append(("action", action))

    async def fake_send_message(self, chat_id: int, text: str, reply_markup: dict | None = None):
        calls.append(("message", text))
        return {"result": {"message_id": 10}}

    async def fake_delete_message(self, chat_id: int, message_id: int):
        calls.append(("delete", str(message_id)))
        return {"ok": True}

    async def fake_delete_message(self, chat_id: int, message_id: int):
        calls.append(("delete", str(message_id)))
        return {"ok": True}

    async def fake_create_or_update(*_args, **_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=99,
            telegram_chat_id=99,
            is_authorized=True,
        )

    async def fake_get_pending_by_user(*_args, **_kwargs):
        return SimpleNamespace(missing_fields_json=["quantity", "expires_on"])

    monkeypatch.setattr(TelegramBotClient, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(TelegramBotClient, "send_message", fake_send_message)
    monkeypatch.setattr(UserRepository, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(DraftRepository, "get_pending_by_user", fake_get_pending_by_user)

    update = TelegramUpdate(
        update_id=2,
        message=TelegramMessage(
            message_id=2,
            from_=TelegramUser(id=99, language_code="es"),
            chat=TelegramChat(id=99, type="private"),
            text="/borradores",
        ),
    )
    parsed = TelegramUpdateParser().parse(update)
    assert parsed is not None

    await router.route(parsed)

    assert calls[0] == ("action", "typing")
    assert calls[1][0] == "message"
    assert "quantity" in calls[1][1]


@pytest.mark.asyncio
async def test_message_router_recommend_command_sends_typing_and_reply(monkeypatch) -> None:
    session = SimpleNamespace()
    router = MessageRouter(session)
    calls: list[tuple[str, str | dict | None]] = []

    async def fake_send_chat_action(self, chat_id: int, action: str = "typing") -> None:
        calls.append(("action", action))

    async def fake_send_message(self, chat_id: int, text: str, reply_markup: dict | None = None):
        calls.append(("message", text))
        return {"result": {"message_id": 10}}

    async def fake_delete_message(self, chat_id: int, message_id: int):
        calls.append(("delete", str(message_id)))
        return {"ok": True}

    async def fake_delete_message(self, chat_id: int, message_id: int):
        calls.append(("delete", str(message_id)))
        return {"ok": True}

    async def fake_create_or_update(*_args, **_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=99,
            telegram_chat_id=99,
            is_authorized=True,
        )

    async def fake_generate_for_user(*_args, **_kwargs):
        return "Sugerencias de comida:\n- Tortilla"

    monkeypatch.setattr(TelegramBotClient, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(TelegramBotClient, "send_message", fake_send_message)
    monkeypatch.setattr(UserRepository, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(RecommendationService, "generate_for_user", fake_generate_for_user)

    update = TelegramUpdate(
        update_id=3,
        message=TelegramMessage(
            message_id=3,
            from_=TelegramUser(id=99, language_code="es"),
            chat=TelegramChat(id=99, type="private"),
            text="/recomendar",
        ),
    )
    parsed = TelegramUpdateParser().parse(update)
    assert parsed is not None

    await router.route(parsed)

    assert calls[0] == ("action", "typing")
    assert calls[1][0] == "message"
    assert "Tortilla" in calls[1][1]


@pytest.mark.asyncio
async def test_message_router_streams_recommendation_command(monkeypatch) -> None:
    session = SimpleNamespace()
    router = MessageRouter(session)
    calls: list[tuple[str, str]] = []

    async def fake_send_chat_action(self, chat_id: int, action: str = "typing") -> None:
        calls.append(("action", action))

    async def fake_send_message(self, chat_id: int, text: str, reply_markup: dict | None = None):
        calls.append(("message", text))
        return {"result": {"message_id": 77}}

    async def fake_edit_message_text(self, chat_id: int, message_id: int, text: str, reply_markup: dict | None = None):
        calls.append(("edit", text))
        return {"result": {"message_id": message_id}}

    async def fake_create_or_update(*_args, **_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=99,
            telegram_chat_id=99,
            is_authorized=True,
        )

    async def fake_generate_for_user(self, user, on_partial_text=None) -> str:
        assert on_partial_text is not None
        await on_partial_text("Sugerencias de comida:\n- Torti")
        await on_partial_text("Sugerencias de comida:\n- Tortilla")
        return "Sugerencias de comida:\n- Tortilla"

    monkeypatch.setattr(TelegramBotClient, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(TelegramBotClient, "send_message", fake_send_message)
    monkeypatch.setattr(TelegramBotClient, "edit_message_text", fake_edit_message_text)
    monkeypatch.setattr(UserRepository, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(RecommendationService, "generate_for_user", fake_generate_for_user)

    update = TelegramUpdate(
        update_id=30,
        message=TelegramMessage(
            message_id=30,
            from_=TelegramUser(id=99, language_code="es"),
            chat=TelegramChat(id=99, type="private"),
            text="/recomendar",
        ),
    )
    parsed = TelegramUpdateParser().parse(update)
    assert parsed is not None

    await router.route(parsed)

    assert calls[0] == ("action", "typing")
    assert ("message", "Sugerencias de comida:\n- Torti") in calls
    assert ("edit", "Sugerencias de comida:\n- Tortilla") in calls


@pytest.mark.asyncio
async def test_message_router_sends_typing_before_text_processing(monkeypatch) -> None:
    session = SimpleNamespace()
    router = MessageRouter(session)
    calls: list[tuple[str, str | dict | None]] = []

    async def fake_send_chat_action(self, chat_id: int, action: str = "typing") -> None:
        calls.append(("action", action))

    async def fake_send_message(self, chat_id: int, text: str, reply_markup: dict | None = None):
        calls.append(("message", text))
        return {"result": {"message_id": 10}}

    async def fake_delete_message(self, chat_id: int, message_id: int):
        calls.append(("delete", str(message_id)))
        return {"ok": True}

    async def fake_create_or_update(*_args, **_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=99,
            telegram_chat_id=99,
            is_authorized=True,
        )

    async def fake_process(*_args, **_kwargs):
        return "Procesado"

    monkeypatch.setattr(TelegramBotClient, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(TelegramBotClient, "send_message", fake_send_message)
    monkeypatch.setattr(TelegramBotClient, "delete_message", fake_delete_message)
    monkeypatch.setattr(UserRepository, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(TextIngestionService, "process", fake_process)

    update = TelegramUpdate(
        update_id=4,
        message=TelegramMessage(
            message_id=4,
            from_=TelegramUser(id=99, language_code="es"),
            chat=TelegramChat(id=99, type="private"),
            text="Guarda 2 huevos",
        ),
    )
    parsed = TelegramUpdateParser().parse(update)
    assert parsed is not None

    await router.route(parsed)

    assert calls[0] == ("action", "typing")
    assert calls[1] == ("message", "Procesando mensaje...")
    assert calls[2] == ("delete", "10")
    assert calls[3] == ("message", "Procesado")


@pytest.mark.asyncio
async def test_message_router_sends_typing_before_audio_processing(monkeypatch) -> None:
    session = SimpleNamespace()
    router = MessageRouter(session)
    calls: list[tuple[str, str | dict | None]] = []

    async def fake_send_chat_action(self, chat_id: int, action: str = "typing") -> None:
        calls.append(("action", action))

    async def fake_send_message(self, chat_id: int, text: str, reply_markup: dict | None = None):
        calls.append(("message", text))
        return {"result": {"message_id": 11}}

    async def fake_delete_message(self, chat_id: int, message_id: int):
        calls.append(("delete", str(message_id)))
        return {"ok": True}

    async def fake_create_or_update(*_args, **_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=99,
            telegram_chat_id=99,
            is_authorized=True,
        )

    async def fake_process(*_args, **_kwargs):
        return "Audio procesado"

    monkeypatch.setattr(TelegramBotClient, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(TelegramBotClient, "send_message", fake_send_message)
    monkeypatch.setattr(TelegramBotClient, "delete_message", fake_delete_message)
    monkeypatch.setattr(UserRepository, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(AudioIngestionService, "process", fake_process)

    update = TelegramUpdate(
        update_id=5,
        message=TelegramMessage(
            message_id=5,
            from_=TelegramUser(id=99, language_code="es"),
            chat=TelegramChat(id=99, type="private"),
            voice=TelegramVoice(file_id="voice-file", mime_type="audio/ogg"),
        ),
    )
    parsed = TelegramUpdateParser().parse(update)
    assert parsed is not None

    await router.route(parsed)

    assert calls[0] == ("action", "typing")
    assert calls[1] == ("message", "Procesando audio...")
    assert calls[2] == ("delete", "11")
    assert calls[3] == ("message", "Audio procesado")
