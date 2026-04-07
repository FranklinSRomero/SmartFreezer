from datetime import date
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.domain.enums import DraftStatus
from app.schemas.telegram import TelegramChat, TelegramMessage, TelegramUpdate, TelegramUser
from app.services.ingestion.message_router import MessageRouter
from app.services.telegram.bot_client import TelegramBotClient
from app.services.telegram.update_parser import TelegramUpdateParser


def _command_update(text: str) -> TelegramUpdate:
    return TelegramUpdate(
        update_id=100,
        message=TelegramMessage(
            message_id=100,
            from_=TelegramUser(id=99, language_code="es"),
            chat=TelegramChat(id=99, type="private"),
            text=text,
        ),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("command", "expected_fragment"),
    [
        ("/agregar", "qué quieres guardar"),
        ("/estado", "registro en curso"),
        ("/vence_hoy", "vence el"),
        ("/vence_semana", "vence el"),
    ],
)
async def test_message_router_handles_new_commands(
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    expected_fragment: str,
) -> None:
    async def fake_flush():
        return None

    router = MessageRouter(session=SimpleNamespace(flush=fake_flush))
    sent: list[str] = []

    async def fake_create_or_update(**_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=99,
            telegram_chat_id=99,
            is_authorized=True,
        )

    async def fake_send_chat_action(self, _chat_id: int, action: str = "typing") -> None:
        return None

    async def fake_send_message(self, _chat_id: int, text: str, reply_markup: dict | None = None) -> None:
        sent.append(text)

    async def fake_state_summary(_user) -> str:
        return "Tienes un registro en curso. Falta: unit."

    async def fake_expiring_today(_user) -> list:
        return [SimpleNamespace(item_name="pollo", expires_on=date(2026, 4, 7))]

    async def fake_expiring_this_week(_user) -> list:
        return [SimpleNamespace(item_name="carne", expires_on=date(2026, 4, 10))]

    async def fake_get_pending_by_user(_user_id):
        return None

    async def fake_clear(_user_id):
        return None

    monkeypatch.setattr(router.users, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(TelegramBotClient, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(TelegramBotClient, "send_message", fake_send_message)
    monkeypatch.setattr(router.queries, "state_summary", fake_state_summary)
    monkeypatch.setattr(router.queries, "expiring_today", fake_expiring_today)
    monkeypatch.setattr(router.queries, "expiring_this_week", fake_expiring_this_week)
    monkeypatch.setattr(router.drafts, "get_pending_by_user", fake_get_pending_by_user)
    monkeypatch.setattr(router.conversations, "clear", fake_clear)

    parsed = TelegramUpdateParser().parse(_command_update(command))
    assert parsed is not None

    await router.route(parsed)

    assert sent
    assert expected_fragment in sent[-1]


@pytest.mark.asyncio
async def test_agregar_command_cancels_pending_draft_and_clears_context(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_flush():
        return None

    router = MessageRouter(session=SimpleNamespace(flush=fake_flush))
    draft = SimpleNamespace(status="pending")
    sent: list[object] = []
    cleared = {"called": False}

    async def fake_create_or_update(**_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=99,
            telegram_chat_id=99,
            is_authorized=True,
        )

    async def fake_send_chat_action(self, _chat_id: int, action: str = "typing") -> None:
        return None

    async def fake_send_message(self, _chat_id: int, text: str, reply_markup: dict | None = None) -> None:
        sent.append((text, reply_markup))

    async def fake_get_pending_by_user(_user_id):
        return draft

    async def fake_clear(_user_id):
        cleared["called"] = True

    monkeypatch.setattr(router.users, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(TelegramBotClient, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(TelegramBotClient, "send_message", fake_send_message)
    monkeypatch.setattr(router.drafts, "get_pending_by_user", fake_get_pending_by_user)
    monkeypatch.setattr(router.conversations, "clear", fake_clear)

    parsed = TelegramUpdateParser().parse(_command_update("/agregar"))
    assert parsed is not None

    await router.route(parsed)

    assert draft.status == DraftStatus.CANCELLED.value
    assert cleared["called"] is True
    assert sent
    assert "registro nuevo" in sent[-1][0]
    assert sent[-1][1] == {"remove_keyboard": True}
