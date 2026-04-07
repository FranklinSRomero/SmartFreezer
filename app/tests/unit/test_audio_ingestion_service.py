from types import SimpleNamespace

import pytest

from app.services.ingestion.audio_ingestion_service import AudioIngestionService
from app.services.ingestion.transcription_service import TranscriptResult
from app.services.telegram.reply_payload import TelegramReply


@pytest.mark.asyncio
async def test_audio_ingestion_returns_user_facing_reply_when_transcription_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = AudioIngestionService(session=SimpleNamespace())

    async def fake_download_file(_file_id: str) -> tuple[bytes, str]:
        return (b"audio-bytes", "voice.ogg")

    async def fake_transcribe(_content: bytes, _source_name: str | None = None, _mime_type: str | None = None):
        return TranscriptResult(text=None, success=False)

    monkeypatch.setattr(service.file_client, "download_file", fake_download_file)
    monkeypatch.setattr(service.transcriber, "transcribe", fake_transcribe)

    reply = await service.process(SimpleNamespace(id=1, timezone="America/Bogota"), "voice-file", "audio/ogg")

    assert isinstance(reply, TelegramReply)
    assert "audio" in reply.text.lower()


@pytest.mark.asyncio
async def test_audio_ingestion_emits_status_updates_in_order(monkeypatch: pytest.MonkeyPatch) -> None:
    service = AudioIngestionService(session=SimpleNamespace())
    user = SimpleNamespace(id=1, timezone="America/Bogota")
    status_updates: list[str] = []

    async def fake_download_file(_file_id: str) -> tuple[bytes, str]:
        return (b"audio-bytes", "voice.ogg")

    async def fake_transcribe(_content: bytes, _source_name: str | None = None, _mime_type: str | None = None):
        return TranscriptResult(text="guarda papas que vencen mañana", success=True)

    async def fake_process(_user, _text: str, on_partial_text=None):
        return TelegramReply(text="ok")

    async def capture_status(text: str) -> None:
        status_updates.append(text)

    monkeypatch.setattr(service.file_client, "download_file", fake_download_file)
    monkeypatch.setattr(service.transcriber, "transcribe", fake_transcribe)
    monkeypatch.setattr(service.text_ingestion, "process", fake_process)

    reply = await service.process(user, "voice-file", "audio/ogg", on_status_update=capture_status)

    assert isinstance(reply, TelegramReply)
    assert status_updates == [
        "Descargando audio...",
        "Transcribiendo audio...",
        "Entendiendo lo que dijiste...",
    ]


@pytest.mark.asyncio
async def test_audio_ingestion_includes_transcript_when_follow_up_question_is_needed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = AudioIngestionService(session=SimpleNamespace())
    user = SimpleNamespace(id=1, timezone="America/Bogota")

    async def fake_download_file(_file_id: str) -> tuple[bytes, str]:
        return (b"audio-bytes", "voice.ogg")

    async def fake_transcribe(_content: bytes, _source_name: str | None = None, _mime_type: str | None = None):
        return TranscriptResult(text="guarda 3 salchipapas", success=True)

    async def fake_process(_user, _text: str, on_partial_text=None):
        return TelegramReply(text="¿Cuál es la fecha de vencimiento?")

    monkeypatch.setattr(service.file_client, "download_file", fake_download_file)
    monkeypatch.setattr(service.transcriber, "transcribe", fake_transcribe)
    monkeypatch.setattr(service.text_ingestion, "process", fake_process)

    reply = await service.process(user, "voice-file", "audio/ogg")

    assert isinstance(reply, TelegramReply)
    assert 'Te entendí: "guarda 3 salchipapas"' in reply.text
    assert "¿Cuál es la fecha de vencimiento?" in reply.text
