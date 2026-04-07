import uuid
from datetime import date

from sqlalchemy import Date, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.domain.enums import InventoryLotStatus


class InventoryLot(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "inventory_lots"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    item_name: Mapped[str] = mapped_column(String(255))
    canonical_item_name: Mapped[str] = mapped_column(String(255))
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(32))
    expires_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    best_before_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    frozen_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    storage_location: Mapped[str | None] = mapped_column(String(128), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default=InventoryLotStatus.ACTIVE.value, index=True)

    user = relationship("User", back_populates="inventory_lots")
    reminders = relationship("Reminder", back_populates="inventory_lot")
