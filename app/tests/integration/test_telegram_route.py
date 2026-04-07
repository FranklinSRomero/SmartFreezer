from app.core.config import get_settings
from app.services.telegram.webhook_service import WebhookService


def test_telegram_webhook_accepts_update(client, monkeypatch) -> None:
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "")
    get_settings.cache_clear()

    async def fake_process_update(self, update) -> None:
        assert update.update_id == 123

    monkeypatch.setattr(WebhookService, "process_update", fake_process_update)

    response = client.post(
        "/webhooks/telegram",
        json={
            "update_id": 123,
            "message": {
                "message_id": 1,
                "from": {"id": 99, "language_code": "es"},
                "chat": {"id": 99, "type": "private"},
                "text": "hola",
            },
        },
    )

    assert response.status_code == 200
    assert response.json()["ok"] is True
    get_settings.cache_clear()
