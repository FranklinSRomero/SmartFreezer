from typing import Any

from pydantic import BaseModel, Field


class TelegramUser(BaseModel):
    id: int
    language_code: str | None = None


class TelegramChat(BaseModel):
    id: int
    type: str


class TelegramVoice(BaseModel):
    file_id: str
    mime_type: str | None = None


class TelegramAudio(BaseModel):
    file_id: str
    mime_type: str | None = None


class TelegramMessage(BaseModel):
    message_id: int
    from_: TelegramUser | None = Field(default=None, alias="from")
    chat: TelegramChat
    text: str | None = None
    voice: TelegramVoice | None = None
    audio: TelegramAudio | None = None

    model_config = {"populate_by_name": True}


class TelegramUpdate(BaseModel):
    update_id: int
    message: TelegramMessage | None = None
    edited_message: TelegramMessage | None = None


class TelegramWebhookResponse(BaseModel):
    ok: bool = True
    detail: str = "accepted"


class TelegramGetFileResponse(BaseModel):
    ok: bool
    result: dict[str, Any]
