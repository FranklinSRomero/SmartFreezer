from app.core.config import get_settings
from app.services.ingestion.transcription_service import TranscriptionService


def test_transcription_service_stub_backend(monkeypatch) -> None:
    monkeypatch.setenv("TRANSCRIPTION_BACKEND", "stub")
    monkeypatch.setenv("TRANSCRIPTION_STUB_TEXT", "dos kilos de pollo")
    get_settings.cache_clear()

    service = TranscriptionService()

    import asyncio

    result = asyncio.run(service.transcribe(b"audio-bytes", "voice.ogg"))
    assert result.success is True
    assert result.text == "dos kilos de pollo"
    get_settings.cache_clear()


def test_transcription_service_uses_gemini_backend(monkeypatch) -> None:
    monkeypatch.setenv("TRANSCRIPTION_BACKEND", "gemini")
    get_settings.cache_clear()

    service = TranscriptionService()

    async def fake_transcribe_audio(audio_bytes: bytes, mime_type: str) -> str:
        assert audio_bytes == b"audio-bytes"
        assert mime_type == "audio/ogg"
        return "dos kilos de pollo"

    monkeypatch.setattr(service.gemini, "transcribe_audio", fake_transcribe_audio)

    import asyncio

    result = asyncio.run(service.transcribe(b"audio-bytes", "voice.ogg", "audio/ogg"))
    assert result.success is True
    assert result.text == "dos kilos de pollo"
    get_settings.cache_clear()


def test_transcription_service_handles_gemini_failure(monkeypatch) -> None:
    monkeypatch.setenv("TRANSCRIPTION_BACKEND", "gemini")
    get_settings.cache_clear()

    service = TranscriptionService()

    async def fake_transcribe_audio(audio_bytes: bytes, mime_type: str) -> str:
        raise RuntimeError("gemini unavailable")

    monkeypatch.setattr(service.gemini, "transcribe_audio", fake_transcribe_audio)

    import asyncio

    result = asyncio.run(service.transcribe(b"audio-bytes", "voice.ogg", "audio/ogg"))
    assert result.success is False
    assert result.text is None
    get_settings.cache_clear()
