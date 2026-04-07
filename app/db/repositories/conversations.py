from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.conversation import ConversationState
from app.domain.enums import ConversationStatus


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create(self, user_id) -> ConversationState:
        result = await self.session.execute(
            select(ConversationState).where(ConversationState.user_id == user_id)
        )
        conversation = result.scalar_one_or_none()
        if conversation is None:
            conversation = ConversationState(user_id=user_id, state=ConversationStatus.IDLE.value)
            self.session.add(conversation)
            await self.session.flush()
        return conversation
