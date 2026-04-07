import uuid
from types import SimpleNamespace

import pytest

from app.services.ingestion.message_router import MessageRouter
from app.services.telegram.reply_payload import TelegramReply


def _message(kind: str):
    base = SimpleNamespace(
        chat=SimpleNamespace(type="private", id=999),
        from_=SimpleNamespace(id=123, language_code="es"),
        text="hola",
        voice=None,
        audio=None,
    )
    if kind == "voice":
        base.voice = SimpleNamespace(file_id="voice-file", mime_type="audio/ogg")
        base.text = None
    return base


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["text", "voice"])
async def test_message_router_emits_chat_action_before_processing(monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    router = MessageRouter(session=SimpleNamespace())
    events: list[str] = []

    async def fake_create_or_update(**kwargs):
        events.append("user")
        return SimpleNamespace(
            id=uuid.uuid4(),
            timezone="America/Bogota",
            telegram_user_id=123,
            telegram_chat_id=999,
            is_authorized=True,
        )

    async def fake_send_chat_action(chat_id: int, action: str = "typing") -> None:
        events.append(f"action:{action}")

    async def fake_send_message(chat_id: int, text: str, reply_markup: dict | None = None) -> None:
        events.append("send_message")

    async def fake_text_process(user, text: str) -> str:
        events.append("text_process")
        return "ok"

    async def fake_audio_process(user, file_id: str, mime_type: str | None = None) -> str:
        events.append("audio_process")
        return "ok"

    monkeypatch.setattr(router.users, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(router.bot, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(router.bot, "send_message", fake_send_message)
    monkeypatch.setattr(router.text_ingestion, "process", fake_text_process)
    monkeypatch.setattr(router.audio_ingestion, "process", fake_audio_process)

    await router.route(SimpleNamespace(kind=kind, message=_message(kind)))

    assert events[0] == "user"
    assert "action:typing" in events
    if kind == "text":
        assert events.index("action:typing") < events.index("text_process")
    else:
        assert events.index("action:typing") < events.index("audio_process")
    assert events[-1] == "send_message"


@pytest.mark.asyncio
async def test_message_router_forwards_reply_markup(monkeypatch: pytest.MonkeyPatch) -> None:
    router = MessageRouter(session=SimpleNamespace())
    sent: dict[str, object] = {}

    async def fake_create_or_update(**kwargs):
        return SimpleNamespace(
            id=uuid.uuid4(),
            timezone="America/Bogota",
            telegram_user_id=123,
            telegram_chat_id=999,
            is_authorized=True,
        )

    async def fake_send_chat_action(chat_id: int, action: str = "typing") -> None:
        return None

    async def fake_send_message(chat_id: int, text: str, reply_markup: dict | None = None) -> None:
        sent["text"] = text
        sent["reply_markup"] = reply_markup

    async def fake_text_process(user, text: str) -> TelegramReply:
        return TelegramReply(
            text="Voy a guardar 2 unidades de huevos. ¿Confirmo?",
            reply_markup={"keyboard": [[{"text": "Sí"}, {"text": "No"}]]},
        )

    monkeypatch.setattr(router.users, "create_or_update", fake_create_or_update)
    monkeypatch.setattr(router.bot, "send_chat_action", fake_send_chat_action)
    monkeypatch.setattr(router.bot, "send_message", fake_send_message)
    monkeypatch.setattr(router.text_ingestion, "process", fake_text_process)

    await router.route(SimpleNamespace(kind="text", message=_message("text")))

    assert sent["text"] == "Voy a guardar 2 unidades de huevos. ¿Confirmo?"
    assert sent["reply_markup"] == {"keyboard": [[{"text": "Sí"}, {"text": "No"}]]}
