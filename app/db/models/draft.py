import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.domain.enums import DraftStatus, DraftType


class Draft(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "drafts"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    draft_type: Mapped[str] = mapped_column(String(64), default=DraftType.INVENTORY_REGISTRATION.value)
    status: Mapped[str] = mapped_column(String(32), default=DraftStatus.PENDING.value, index=True)
    missing_fields_json: Mapped[list[str]] = mapped_column(JSONB, default=list)
    raw_input_text: Mapped[str] = mapped_column(Text)
    extracted_payload_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    validated_payload_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    last_prompt_key: Mapped[str | None] = mapped_column(String(128), nullable=True)

    user = relationship("User", back_populates="drafts")
