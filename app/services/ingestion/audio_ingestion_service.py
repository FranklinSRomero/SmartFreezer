from collections.abc import Awaitable, Callable

from app.services.ingestion.text_ingestion_service import TextIngestionService
from app.services.ingestion.transcription_service import TranscriptionService
from app.services.telegram.file_client import TelegramFileClient
from app.services.telegram.reply_payload import TelegramReply, text_reply
from app.templates.telegram_messages import transcription_failed


class AudioIngestionService:
    def __init__(self, session) -> None:
        self.file_client = TelegramFileClient()
        self.transcriber = TranscriptionService()
        self.text_ingestion = TextIngestionService(session)

    async def process(
        self,
        user,
        file_id: str,
        mime_type: str | None = None,
        on_partial_text: Callable[[str], Awaitable[None]] | None = None,
        on_status_update: Callable[[str], Awaitable[None]] | None = None,
    ):
        if on_status_update is not None:
            await on_status_update("Descargando audio...")
        try:
            content, source_name = await self.file_client.download_file(file_id)
        except Exception:
            return text_reply(transcription_failed())
        if on_status_update is not None:
            await on_status_update("Transcribiendo audio...")
        transcript = await self.transcriber.transcribe(content, source_name, mime_type)
        if not transcript.success or not transcript.text:
            return text_reply(transcription_failed())
        if on_status_update is not None:
            await on_status_update("Entendiendo lo que dijiste...")
        reply = await self.text_ingestion.process(user, transcript.text, on_partial_text=on_partial_text)
        return self._attach_transcript_when_useful(reply, transcript.text)

    @staticmethod
    def _attach_transcript_when_useful(reply, transcript_text: str):
        if not reply or not isinstance(reply, TelegramReply):
            return reply
        normalized_reply = reply.text.strip().lower()
        should_echo_transcript = (
            "¿" in reply.text
            or normalized_reply.startswith("no entend")
            or normalized_reply.startswith("no alcancé")
            or normalized_reply.startswith("no alcance")
        )
        if not should_echo_transcript:
            return reply
        return TelegramReply(
            text=f'Te entendí: "{transcript_text}"\n\n{reply.text}',
            reply_markup=reply.reply_markup,
        )
