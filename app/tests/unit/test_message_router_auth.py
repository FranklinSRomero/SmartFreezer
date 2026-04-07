from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.core.config import get_settings
from app.services.ingestion.message_router import MessageRouter


def _message(kind: str, text: str = "hola"):
    return SimpleNamespace(
        chat=SimpleNamespace(type="private", id=999),
        from_=SimpleNamespace(id=123, language_code="es"),
        text=text if kind == "command" or kind == "text" else None,
        voice=None,
        audio=None,
    )


@pytest.mark.asyncio
async def test_message_router_blocks_unauthorized_text_when_auth_is_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TELEGRAM_AUTH_CODE", "secreto")
    get_settings.cache_clear()
    router = MessageRouter(session=SimpleNamespace())
    sent: dict[str, object] = {}

    async def fake_create_or_update(**_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=123,
            telegram_chat_id=999,
            is_authorized=False,
        )

    async def fake_send_chat_action(chat_id: int, action: str = "typing") -> None:
        return None

    async def fake_send_message(chat_id: int, text: str, reply_markup: dict | None = None) -> None:
        sent["text"] = text

    async def fake_process(*_args, **_kwargs):
        raise AssertionError("text processing should not run for unauthorized chats")

    monkeypatch.setattr(router.users, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(router.bot, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(router.bot, "send_message", fake_send_message)
    monkeypatch.setattr(router.text_ingestion, "process", fake_process)

    await router.route(SimpleNamespace(kind="text", message=_message("text")))

    assert "Usa /auth" in str(sent["text"])
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_message_router_auth_command_marks_user_authorized(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TELEGRAM_AUTH_CODE", "secreto")
    get_settings.cache_clear()
    router = MessageRouter(session=SimpleNamespace())
    sent: dict[str, object] = {}
    marked = {"authorized": False}

    async def fake_create_or_update(**_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=123,
            telegram_chat_id=999,
            is_authorized=False,
        )

    async def fake_mark_authorized(_user_id, is_authorized: bool = True):
        marked["authorized"] = is_authorized
        return None

    async def fake_send_chat_action(chat_id: int, action: str = "typing") -> None:
        return None

    async def fake_send_message(chat_id: int, text: str, reply_markup: dict | None = None) -> None:
        sent["text"] = text

    monkeypatch.setattr(router.users, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(router.users, "mark_authorized", fake_mark_authorized)
    monkeypatch.setattr(router.bot, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(router.bot, "send_message", fake_send_message)

    await router.route(SimpleNamespace(kind="command", message=_message("command", "/auth secreto")))

    assert marked["authorized"] is True
    assert "Chat autorizado" in str(sent["text"])
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_message_router_auth_command_without_code_shows_usage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TELEGRAM_AUTH_CODE", "secreto")
    get_settings.cache_clear()
    router = MessageRouter(session=SimpleNamespace())
    sent: dict[str, object] = {}

    async def fake_create_or_update(**_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=123,
            telegram_chat_id=999,
            is_authorized=False,
        )

    async def fake_send_chat_action(chat_id: int, action: str = "typing") -> None:
        return None

    async def fake_send_message(chat_id: int, text: str, reply_markup: dict | None = None) -> None:
        sent["text"] = text

    monkeypatch.setattr(router.users, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(router.bot, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(router.bot, "send_message", fake_send_message)

    await router.route(SimpleNamespace(kind="command", message=_message("command", "/auth")))

    assert "Para autorizar este chat usa /auth" in str(sent["text"])
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_message_router_start_is_available_before_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TELEGRAM_AUTH_CODE", "secreto")
    get_settings.cache_clear()
    router = MessageRouter(session=SimpleNamespace())
    sent: dict[str, object] = {}

    async def fake_create_or_update(**_kwargs):
        return SimpleNamespace(
            id=uuid4(),
            timezone="America/Bogota",
            telegram_user_id=123,
            telegram_chat_id=999,
            is_authorized=False,
        )

    async def fake_send_chat_action(chat_id: int, action: str = "typing") -> None:
        return None

    async def fake_send_message(chat_id: int, text: str, reply_markup: dict | None = None) -> None:
        sent["text"] = text

    monkeypatch.setattr(router.users, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(router.bot, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(router.bot, "send_message", fake_send_message)

    await router.route(SimpleNamespace(kind="command", message=_message("command", "/start")))

    assert "Primero autoriza este chat con /auth TU_CODIGO." in str(sent["text"])
    assert "/inventario" in str(sent["text"])
    get_settings.cache_clear()
