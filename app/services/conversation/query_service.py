from collections.abc import Awaitable, Callable

from datetime import timedelta

from app.core.timezone import now_in_timezone
from app.db.repositories.drafts import DraftRepository
from app.db.repositories.inventory import InventoryRepository
from app.db.repositories.recommendations import RecommendationRepository
from app.db.repositories.reminders import ReminderRepository
from app.services.recommendations.recommendation_service import RecommendationService
from app.services.telegram.reply_builder import ReplyBuilder


class ConversationQueryService:
    def __init__(
        self,
        inventory: InventoryRepository,
        drafts: DraftRepository,
        reminders: ReminderRepository,
        recommendations: RecommendationRepository,
    ) -> None:
        self.inventory = inventory
        self.drafts = drafts
        self.reminders = reminders
        self.recommendations = recommendations
        self.reply_builder = ReplyBuilder()

    async def handle_intent(
        self,
        intent: str,
        user,
        on_partial_text: Callable[[str], Awaitable[None]] | None = None,
    ) -> str | None:
        if intent == "query_inventory":
            lots = await self.inventory.list_active_by_user(user.id)
            return self.reply_builder.build_inventory_summary(lots)
        if intent == "query_pending_drafts":
            draft = await self.drafts.get_pending_by_user(user.id)
            return self.reply_builder.build_draft_summary(draft)
        if intent == "query_upcoming_reminders":
            upcoming = await self.reminders.upcoming_by_user(user.id, now_in_timezone(user.timezone))
            return self.reply_builder.build_upcoming_reminders(upcoming)
        if intent == "query_expiring_inventory":
            expiring = await self._expiring_within_days(user, 7)
            return self.reply_builder.build_expiring_inventory(expiring)
        if intent == "recommend_meal":
            return await RecommendationService(self.inventory, self.recommendations).generate_for_user(
                user,
                on_partial_text=on_partial_text,
            )
        if intent == "help":
            return self.reply_builder.build_help()
        return None

    async def expiring_today(self, user) -> list:
        return await self._expiring_within_days(user, 0)

    async def expiring_this_week(self, user) -> list:
        return await self._expiring_within_days(user, 7)

    async def state_summary(self, user) -> str:
        draft = await self.drafts.get_pending_by_user(user.id)
        lots = await self.inventory.list_active_by_user(user.id)
        return self.reply_builder.build_state_summary(draft, lots)

    async def _expiring_within_days(self, user, days: int) -> list:
        lots = await self.inventory.list_active_by_user(user.id)
        today = now_in_timezone(user.timezone).date()
        upper_bound = today + timedelta(days=days)
        return [
            lot
            for lot in lots
            if lot.expires_on is not None and today <= lot.expires_on <= upper_bound
        ]
