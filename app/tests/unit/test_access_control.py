import hashlib

from app.core.config import get_settings
from app.services.telegram.access_control import TelegramAccessControl


def test_access_control_prefers_plain_auth_code(monkeypatch) -> None:
    monkeypatch.setenv("TELEGRAM_AUTH_CODE", "secreto")
    monkeypatch.setenv("TELEGRAM_AUTH_TOKEN_HASH", hashlib.sha256(b"otro").hexdigest())
    get_settings.cache_clear()

    access = TelegramAccessControl()

    assert access.auth_mode() == "code"
    assert access.verify_auth_code("secreto") is True
    assert access.verify_auth_code("otro") is False

    get_settings.cache_clear()


def test_access_control_supports_legacy_hash(monkeypatch) -> None:
    monkeypatch.setenv("TELEGRAM_AUTH_CODE", "")
    monkeypatch.setenv("TELEGRAM_AUTH_TOKEN_HASH", hashlib.sha256(b"secreto").hexdigest())
    get_settings.cache_clear()

    access = TelegramAccessControl()

    assert access.auth_mode() == "hash"
    assert access.verify_auth_code("secreto") is True

    get_settings.cache_clear()


def test_access_control_warns_about_non_hex_hash(monkeypatch) -> None:
    monkeypatch.setenv("TELEGRAM_AUTH_CODE", "")
    monkeypatch.setenv("TELEGRAM_AUTH_TOKEN_HASH", "ELAWOOO")
    get_settings.cache_clear()

    access = TelegramAccessControl()

    warning = access.config_warning()
    assert warning is not None
    assert "does not look like a SHA-256" in warning

    get_settings.cache_clear()
