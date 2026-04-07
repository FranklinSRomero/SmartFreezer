from app.schemas.telegram import TelegramMessage, TelegramUpdate


class ParsedUpdate:
    def __init__(self, message: TelegramMessage, kind: str) -> None:
        self.message = message
        self.kind = kind


class TelegramUpdateParser:
    def parse(self, update: TelegramUpdate) -> ParsedUpdate | None:
        message = update.message or update.edited_message
        if message is None:
            return None
        if message.text:
            kind = "command" if message.text.startswith("/") else "text"
            return ParsedUpdate(message=message, kind=kind)
        if message.voice:
            return ParsedUpdate(message=message, kind="voice")
        if message.audio:
            return ParsedUpdate(message=message, kind="audio")
        return ParsedUpdate(message=message, kind="unsupported")
