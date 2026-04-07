from enum import StrEnum


class ConversationStatus(StrEnum):
    IDLE = "idle"
    AWAITING_DRAFT_FIELD = "awaiting_draft_field"
    AWAITING_CONFIRMATION = "awaiting_confirmation"


class DraftStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class DraftType(StrEnum):
    INVENTORY_REGISTRATION = "inventory_registration"


class InventoryLotStatus(StrEnum):
    ACTIVE = "active"
    CONSUMED = "consumed"
    DISCARDED = "discarded"
    EXPIRED = "expired"


class ReminderKind(StrEnum):
    EXPIRY_WARNING = "expiry_warning"
    EXPIRY_DUE = "expiry_due"


class ReminderStatus(StrEnum):
    SCHEDULED = "scheduled"
    SENT = "sent"
    FAILED = "failed"
    CANCELLED = "cancelled"
