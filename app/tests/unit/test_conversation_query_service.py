from datetime import date, datetime
from types import SimpleNamespace

import pytest

from app.db.repositories.drafts import DraftRepository
from app.db.repositories.inventory import InventoryRepository
from app.db.repositories.recommendations import RecommendationRepository
from app.db.repositories.reminders import ReminderRepository
from app.services.conversation.query_service import ConversationQueryService
from app.services.recommendations.recommendation_service import RecommendationService


class FakeInventoryRepository(InventoryRepository):
    def __init__(self, lots) -> None:
        self.lots = lots
        self.session = None

    async def list_active_by_user(self, user_id):
        return self.lots


class FakeDraftRepository(DraftRepository):
    def __init__(self, draft) -> None:
        self.draft = draft
        self.session = None

    async def get_pending_by_user(self, user_id):
        return self.draft


class FakeReminderRepository(ReminderRepository):
    def __init__(self, reminders) -> None:
        self.reminders = reminders
        self.session = None

    async def upcoming_by_user(self, user_id, now, limit: int = 5):
        return self.reminders


class FakeRecommendationRepository(RecommendationRepository):
    def __init__(self) -> None:
        self.session = None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "intent, expected_fragment",
    [
        ("query_inventory", "Inventario actual"),
        ("query_pending_drafts", "borrador"),
        ("query_upcoming_reminders", "Próximos recordatorios"),
        ("query_expiring_inventory", "Próximos vencimientos"),
        ("recommend_meal", "Sugerencias de comida"),
        ("help", "Puedo registrar alimentos"),
    ],
)
async def test_handle_intent_routes_expected_user_facing_reply(
    monkeypatch,
    intent: str,
    expected_fragment: str,
) -> None:
    lots = [SimpleNamespace(item_name="huevos", quantity=12, unit="unidad", expires_on=date(2026, 4, 10))]
    draft = SimpleNamespace(missing_fields_json=["quantity", "expires_on"])
    reminders = [
        SimpleNamespace(
            payload_json={"item_name": "huevos"},
            kind="expiry_warning",
            remind_at=datetime(2026, 4, 8),
        )
    ]
    user = SimpleNamespace(id=123, timezone="America/Bogota")

    service = ConversationQueryService(
        inventory=FakeInventoryRepository(lots),
        drafts=FakeDraftRepository(draft),
        reminders=FakeReminderRepository(reminders),
        recommendations=FakeRecommendationRepository(),
    )

    async def fake_generate_for_user(self, user, on_partial_text=None) -> str:
        return "Sugerencias de comida:\n- Tortilla"

    monkeypatch.setattr(RecommendationService, "generate_for_user", fake_generate_for_user)

    reply = await service.handle_intent(intent, user)

    assert reply is not None
    assert expected_fragment in reply


@pytest.mark.asyncio
async def test_inventory_summary_uses_natural_container_wording() -> None:
    lots = [SimpleNamespace(item_name="paquetes de gomitas", quantity=3, unit="unidad", expires_on=date(2026, 4, 20))]
    service = ConversationQueryService(
        inventory=FakeInventoryRepository(lots),
        drafts=FakeDraftRepository(None),
        reminders=FakeReminderRepository([]),
        recommendations=FakeRecommendationRepository(),
    )
    user = SimpleNamespace(id=123, timezone="America/Bogota")

    reply = await service.handle_intent("query_inventory", user)

    assert reply is not None
    assert "3 paquetes de gomitas" in reply


@pytest.mark.asyncio
async def test_upcoming_reminders_use_human_labels_and_prefer_inventory_lot_name() -> None:
    reminders = [
        SimpleNamespace(
            payload_json={"item_name": "nombre viejo"},
            inventory_lot=SimpleNamespace(item_name="paquetes de galletas"),
            kind="expiry_warning",
            remind_at=datetime(2026, 4, 10),
        ),
        SimpleNamespace(
            payload_json={"item_name": "leche"},
            inventory_lot=SimpleNamespace(item_name="leche"),
            kind="expiry_due",
            remind_at=datetime(2026, 4, 12),
        ),
    ]
    service = ConversationQueryService(
        inventory=FakeInventoryRepository([]),
        drafts=FakeDraftRepository(None),
        reminders=FakeReminderRepository(reminders),
        recommendations=FakeRecommendationRepository(),
    )
    user = SimpleNamespace(id=123, timezone="America/Bogota")

    reply = await service.handle_intent("query_upcoming_reminders", user)

    assert reply is not None
    assert "paquetes de galletas: vence pronto el 2026-04-10" in reply
    assert "leche: vence el 2026-04-12" in reply
    assert "nombre viejo" not in reply
