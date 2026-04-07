import logging
from dataclasses import dataclass
from mimetypes import guess_type

from app.core.config import get_settings
from app.services.llm.gemini_client import GeminiClient

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class TranscriptResult:
    text: str | None
    success: bool


class TranscriptionService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.gemini = GeminiClient()

    async def transcribe(
        self,
        content: bytes,
        source_name: str | None = None,
        mime_type: str | None = None,
    ) -> TranscriptResult:
        if self.settings.transcription_backend == "stub" and self.settings.transcription_stub_text:
            return TranscriptResult(text=self.settings.transcription_stub_text, success=True)
        if self.settings.transcription_backend == "gemini":
            resolved_mime_type = mime_type or self._infer_mime_type(source_name)
            try:
                transcript = await self.gemini.transcribe_audio(content, resolved_mime_type)
            except Exception:
                logger.exception("Audio transcription failed.")
                return TranscriptResult(text=None, success=False)
            return TranscriptResult(text=transcript or None, success=bool(transcript))
        return TranscriptResult(text=None, success=False)

    @staticmethod
    def _infer_mime_type(source_name: str | None) -> str:
        guessed, _ = guess_type(source_name or "")
        return guessed or "audio/ogg"
