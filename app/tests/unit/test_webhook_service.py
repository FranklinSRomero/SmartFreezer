from types import SimpleNamespace

import pytest

from app.services.telegram.webhook_service import WebhookService


@pytest.mark.asyncio
async def test_webhook_service_rolls_back_failed_transaction(monkeypatch: pytest.MonkeyPatch) -> None:
    session_events: list[str] = []

    class FakeSession:
        async def commit(self) -> None:
            session_events.append("commit")

        async def rollback(self) -> None:
            session_events.append("rollback")

    service = WebhookService(FakeSession())

    async def fake_has_processed_update(_update_id: int) -> bool:
        return False

    async def fake_create(_event_log) -> None:
        return None

    monkeypatch.setattr(service.idempotency, "has_processed_update", fake_has_processed_update)
    monkeypatch.setattr(service.event_logs, "create", fake_create)
    monkeypatch.setattr(
        service.parser,
        "parse",
        lambda _update: SimpleNamespace(kind="text", message=SimpleNamespace(chat=SimpleNamespace(id=99))),
    )

    async def fake_route(_parsed_update) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(service.router, "route", fake_route)

    update = SimpleNamespace(update_id=777, model_dump=lambda mode="json": {"update_id": 777})

    await service.process_update(update)

    assert session_events == ["rollback", "commit"]
