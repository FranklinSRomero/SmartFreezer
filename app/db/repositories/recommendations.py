from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.recommendation import Recommendation


class RecommendationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, recommendation: Recommendation) -> Recommendation:
        self.session.add(recommendation)
        await self.session.flush()
        return recommendation
