from app.db.repositories.conversations import ConversationRepository
from app.domain.enums import ConversationStatus


class ConversationStateService:
    def __init__(self, conversations: ConversationRepository) -> None:
        self.conversations = conversations

    async def get_or_create(self, user_id):
        return await self.conversations.get_or_create(user_id)

    async def mark_waiting_for_draft(self, user_id, draft_id, field_name: str) -> None:
        conversation = await self.conversations.get_or_create(user_id)
        conversation.state = ConversationStatus.AWAITING_DRAFT_FIELD.value
        conversation.active_draft_id = draft_id
        current_context = dict(conversation.context_json or {})
        conversation.context_json = {
            **current_context,
            "field_name": field_name,
            "mode": "draft_field",
            "retry_count": 0,
        }

    async def mark_waiting_for_slot_selection(self, user_id, draft_id) -> None:
        conversation = await self.conversations.get_or_create(user_id)
        conversation.state = ConversationStatus.AWAITING_DRAFT_FIELD.value
        conversation.active_draft_id = draft_id
        conversation.context_json = {
            **dict(conversation.context_json or {}),
            "mode": "slot_selection",
            "retry_count": 0,
        }

    async def mark_waiting_confirmation(self, user_id, draft_id, doubtful_fields: list[str] | None = None) -> None:
        conversation = await self.conversations.get_or_create(user_id)
        conversation.state = ConversationStatus.AWAITING_CONFIRMATION.value
        conversation.active_draft_id = draft_id
        conversation.context_json = {
            "awaiting": "confirmation",
            "doubtful_fields": list(doubtful_fields or []),
            "retry_count": 0,
        }

    async def set_retry_count(self, user_id, retry_count: int) -> None:
        conversation = await self.conversations.get_or_create(user_id)
        context = dict(conversation.context_json or {})
        context["retry_count"] = retry_count
        conversation.context_json = context

    async def clear(self, user_id) -> None:
        conversation = await self.conversations.get_or_create(user_id)
        conversation.state = ConversationStatus.IDLE.value
        conversation.active_draft_id = None
        conversation.context_json = {}
