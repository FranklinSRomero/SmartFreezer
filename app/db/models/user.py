
from sqlalchemy import BigInteger, Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import DEFAULT_LANGUAGE
from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    telegram_user_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    telegram_chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    language_code: Mapped[str] = mapped_column(String(8), default=DEFAULT_LANGUAGE)
    timezone: Mapped[str] = mapped_column(String(64), default="America/Bogota")
    is_authorized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    conversations = relationship("ConversationState", back_populates="user")
    drafts = relationship("Draft", back_populates="user")
    inventory_lots = relationship("InventoryLot", back_populates="user")
    reminders = relationship("Reminder", back_populates="user")
    recommendations = relationship("Recommendation", back_populates="user")
