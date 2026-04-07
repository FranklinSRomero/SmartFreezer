from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=False, env_file=".env", extra="ignore")

    app_name: str = Field(default="smartfreezer", alias="APP_NAME")
    app_env: str = Field(default="local", alias="APP_ENV")
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    database_url: str = Field(
        default="postgresql+asyncpg://smartfreezer:smartfreezer@localhost:5432/smartfreezer",
        alias="DATABASE_URL",
    )
    sync_database_url: str = Field(
        default="postgresql+psycopg://smartfreezer:smartfreezer@localhost:5432/smartfreezer",
        alias="SYNC_DATABASE_URL",
    )
    default_timezone: str = Field(default="America/Bogota", alias="DEFAULT_TIMEZONE")
    telegram_bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")
    telegram_webhook_secret: str = Field(default="", alias="TELEGRAM_WEBHOOK_SECRET")
    telegram_auth_code: str = Field(default="", alias="TELEGRAM_AUTH_CODE")
    telegram_auth_token_hash: str = Field(default="", alias="TELEGRAM_AUTH_TOKEN_HASH")
    telegram_allowed_chat_ids_raw: str = Field(default="", alias="TELEGRAM_ALLOWED_CHAT_IDS")
    telegram_allowed_user_ids_raw: str = Field(default="", alias="TELEGRAM_ALLOWED_USER_IDS")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.0-flash", alias="GEMINI_MODEL")
    transcription_backend: str = Field(default="gemini", alias="TRANSCRIPTION_BACKEND")
    transcription_stub_text: str = Field(default="", alias="TRANSCRIPTION_STUB_TEXT")
    reminder_poll_seconds: int = Field(default=60, alias="REMINDER_POLL_SECONDS")
    enable_dev_routes: bool = Field(default=True, alias="ENABLE_DEV_ROUTES")

    @property
    def telegram_allowed_chat_ids(self) -> set[int]:
        return _parse_int_csv(self.telegram_allowed_chat_ids_raw)

    @property
    def telegram_allowed_user_ids(self) -> set[int]:
        return _parse_int_csv(self.telegram_allowed_user_ids_raw)

    @property
    def telegram_auth_enabled(self) -> bool:
        return bool(
            self.telegram_auth_code
            or self.telegram_auth_token_hash
            or self.telegram_allowed_chat_ids
            or self.telegram_allowed_user_ids
        )

    @property
    def telegram_auth_mode(self) -> str:
        if self.telegram_allowed_chat_ids or self.telegram_allowed_user_ids:
            return "allowlist"
        if self.telegram_auth_code:
            return "code"
        if self.telegram_auth_token_hash:
            return "hash"
        return "disabled"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def _parse_int_csv(raw_value: str) -> set[int]:
    values: set[int] = set()
    for chunk in raw_value.split(","):
        item = chunk.strip()
        if not item:
            continue
        values.add(int(item))
    return values
