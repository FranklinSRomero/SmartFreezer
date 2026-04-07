from collections.abc import Awaitable, Callable

from app.core.timezone import now_in_timezone
from app.db.models.recommendation import Recommendation
from app.db.repositories.inventory import InventoryRepository
from app.db.repositories.recommendations import RecommendationRepository
from app.domain.rules.meal_policy import prioritize_lots_for_recommendation
from app.services.llm.gemini_client import GeminiClient


class RecommendationService:
    def __init__(self, inventory: InventoryRepository, recommendations: RecommendationRepository) -> None:
        self.inventory = inventory
        self.recommendations = recommendations
        self.gemini = GeminiClient()

    async def generate_for_user(
        self,
        user,
        on_partial_text: Callable[[str], Awaitable[None]] | None = None,
    ) -> str:
        lots = await self.inventory.list_active_by_user(user.id)
        snapshot = prioritize_lots_for_recommendation(
            [
                {
                    "item_name": lot.item_name,
                    "quantity": lot.quantity,
                    "unit": lot.unit,
                    "expires_on": lot.expires_on.isoformat() if lot.expires_on else None,
                    "created_at": lot.created_at.isoformat(),
                }
                for lot in lots
            ]
        )
        text = await self.gemini.generate_recommendation_text(snapshot, on_partial_text=on_partial_text)
        recommendation = Recommendation(
            user_id=user.id,
            requested_at=now_in_timezone(user.timezone),
            basis_json={"items": snapshot},
            response_text=text,
        )
        await self.recommendations.create(recommendation)
        return text
