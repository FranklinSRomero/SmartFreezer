from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.user import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_telegram_user_id(self, telegram_user_id: int) -> User | None:
        result = await self.session.execute(
            select(User).where(User.telegram_user_id == telegram_user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id) -> User | None:
        result = await self.session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def create_or_update(
        self, telegram_user_id: int, telegram_chat_id: int, language_code: str, timezone: str
    ) -> User:
        user = await self.get_by_telegram_user_id(telegram_user_id)
        if user is None:
            user = User(
                telegram_user_id=telegram_user_id,
                telegram_chat_id=telegram_chat_id,
                language_code=language_code,
                timezone=timezone,
            )
            self.session.add(user)
        else:
            user.telegram_chat_id = telegram_chat_id
            user.language_code = language_code
            user.timezone = timezone
        await self.session.flush()
        return user

    async def mark_authorized(self, user_id, is_authorized: bool = True) -> User | None:
        user = await self.get_by_id(user_id)
        if user is None:
            return None
        user.is_authorized = is_authorized
        await self.session.flush()
        return user
