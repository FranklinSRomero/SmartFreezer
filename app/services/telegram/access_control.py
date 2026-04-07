import hashlib
import hmac
import re

from app.core.config import get_settings

HEX_64_RE = re.compile(r"^[0-9a-f]{64}$")


class TelegramAccessControl:
    def __init__(self) -> None:
        self.settings = get_settings()

    def is_static_allowed(self, telegram_user_id: int, telegram_chat_id: int) -> bool:
        return (
            telegram_chat_id in self.settings.telegram_allowed_chat_ids
            or telegram_user_id in self.settings.telegram_allowed_user_ids
        )

    def auth_required(self) -> bool:
        return self.settings.telegram_auth_enabled

    def auth_mode(self) -> str:
        return self.settings.telegram_auth_mode

    def config_warning(self) -> str | None:
        if self.settings.telegram_auth_code:
            return None
        if self.settings.telegram_auth_token_hash and not HEX_64_RE.fullmatch(
            self.settings.telegram_auth_token_hash.lower()
        ):
            return (
                "TELEGRAM_AUTH_TOKEN_HASH does not look like a SHA-256 hex string. "
                "Use TELEGRAM_AUTH_CODE for a plain secret or provide a 64-character hex hash."
            )
        return None

    def verify_auth_code(self, code: str) -> bool:
        if self.settings.telegram_auth_code:
            return hmac.compare_digest(code.strip(), self.settings.telegram_auth_code.strip())
        if not self.settings.telegram_auth_token_hash:
            return False
        candidate_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()
        return hmac.compare_digest(candidate_hash, self.settings.telegram_auth_token_hash.lower())
