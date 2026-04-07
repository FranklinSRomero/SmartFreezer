from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.draft import Draft
from app.domain.enums import DraftStatus


class DraftRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, draft: Draft) -> Draft:
        self.session.add(draft)
        await self.session.flush()
        return draft

    async def get_pending_by_user(self, user_id) -> Draft | None:
        result = await self.session.execute(
            select(Draft)
            .where(Draft.user_id == user_id, Draft.status == DraftStatus.PENDING.value)
            .order_by(Draft.created_at.desc())
        )
        return result.scalars().first()

    async def get_by_id(self, draft_id) -> Draft | None:
        result = await self.session.execute(select(Draft).where(Draft.id == draft_id))
        return result.scalar_one_or_none()

    async def list_pending(self) -> list[Draft]:
        result = await self.session.execute(
            select(Draft)
            .where(Draft.status == DraftStatus.PENDING.value)
            .order_by(Draft.created_at.desc())
        )
        return list(result.scalars().all())
