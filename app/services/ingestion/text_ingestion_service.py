from collections.abc import Awaitable, Callable

from app.core.config import get_settings
from app.core.timezone import now_in_timezone
from app.db.repositories.conversations import ConversationRepository
from app.db.repositories.drafts import DraftRepository
from app.db.repositories.inventory import InventoryRepository
from app.db.repositories.recommendations import RecommendationRepository
from app.db.repositories.reminders import ReminderRepository
from app.domain.rules.quantities import has_explicit_container
from app.services.conversation.conversation_state_service import ConversationStateService
from app.services.conversation.query_service import ConversationQueryService
from app.services.ingestion.draft_completion_service import DraftCompletionService
from app.services.ingestion.normalization_service import NormalizationService
from app.services.ingestion.validation_service import ValidationService
from app.services.inventory.inventory_service import InventoryService
from app.services.llm.gemini_client import GeminiClient
from app.services.telegram.reply_payload import (
    TelegramReply,
    clear_keyboard_reply,
    confirmation_reply,
    correction_slot_reply,
    date_reply,
    text_reply,
    unit_reply,
    yes_no_cancel_reply,
)
from app.templates.telegram_messages import (
    correction_slot_prompt,
    draft_confirmation,
    draft_resumed,
    needs_more_details,
    registration_success,
    slot_confirmation,
)


class TextIngestionService:
    def __init__(self, session) -> None:
        self.session = session
        self.settings = get_settings()
        self.gemini = GeminiClient()
        self.normalizer = NormalizationService()
        self.validator = ValidationService()
        self.drafts = DraftRepository(session)
        self.reminders = ReminderRepository(session)
        self.conversations = ConversationStateService(ConversationRepository(session))
        self.inventory = InventoryService(InventoryRepository(session), ReminderRepository(session))
        self.draft_completion = DraftCompletionService(self.drafts)
        self.queries = ConversationQueryService(
            inventory=InventoryRepository(session),
            drafts=self.drafts,
            reminders=self.reminders,
            recommendations=RecommendationRepository(session),
        )

    async def process(
        self,
        user,
        text: str,
        on_partial_text: Callable[[str], Awaitable[None]] | None = None,
    ) -> str | TelegramReply:
        now = now_in_timezone(user.timezone or self.settings.default_timezone)
        conversation = await self.conversations.get_or_create(user.id)
        context = dict(getattr(conversation, "context_json", {}) or {})

        if conversation.active_draft_id:
            draft = await self.drafts.get_by_id(conversation.active_draft_id)
            if draft and draft.status == "pending":
                if self._is_cancel(text):
                    draft.status = "cancelled"
                    await self.conversations.clear(user.id)
                    await self.session.flush()
                    return clear_keyboard_reply("Cancelé el borrador actual.")
                if self._is_restart(text):
                    draft.status = "cancelled"
                    await self.conversations.clear(user.id)
                    await self.session.flush()
                    return clear_keyboard_reply("Listo. Empecemos de nuevo. Dime qué quieres guardar.")
                if context.get("mode") == "slot_selection":
                    selected_field = self.draft_completion.slot_from_label(text)
                    if selected_field is not None:
                        draft.last_prompt_key = selected_field
                        await self.conversations.mark_waiting_for_draft(user.id, draft.id, selected_field)
                        await self.session.flush()
                        return self._reply_for_field(selected_field, self.draft_completion.next_prompt(draft))

                waiting_confirmation = getattr(conversation, "state", None) == "awaiting_confirmation"
                ready_for_confirmation = not draft.missing_fields_json and bool(draft.validated_payload_json)
                if waiting_confirmation or ready_for_confirmation:
                    if not waiting_confirmation:
                        doubtful_fields = self._determine_doubtful_fields(
                            draft.extracted_payload_json,
                            draft.validated_payload_json,
                        )
                        await self.conversations.mark_waiting_confirmation(user.id, draft.id, doubtful_fields)
                        await self.session.flush()
                        return self._build_confirmation_reply(draft, doubtful_fields)
                    return await self._handle_confirmation_turn(user, draft, text, now, context)
                return await self._handle_draft_turn(user, draft, text, now, context)

        recovered_reply = await self._recover_or_reject_stray_confirmation(user, text, now)
        if recovered_reply is not None:
            return recovered_reply

        intent = await self.gemini.classify_text_intent(text)
        query_reply = await self.queries.handle_intent(intent, user, on_partial_text=on_partial_text)
        if query_reply is not None:
            return clear_keyboard_reply(query_reply)

        extracted = await self.gemini.extract_inventory(text)
        if not any(extracted.values()):
            return text_reply(needs_more_details())
        normalized = self.normalizer.normalize(extracted, now)
        validated = self.validator.validate(normalized)
        doubtful_fields = self._determine_doubtful_fields(extracted, validated.payload)
        if validated.is_valid and self._can_auto_persist(extracted, validated.payload, doubtful_fields):
            lot = await self.inventory.create_lot(user.id, validated.payload, user.timezone)
            await self.conversations.clear(user.id)
            return clear_keyboard_reply(
                registration_success(
                    lot.item_name,
                    lot.quantity,
                    lot.unit,
                    lot.expires_on.isoformat() if lot.expires_on else None,
                )
            )

        draft = await self.draft_completion.create_draft(user.id, text, extracted, now)
        if validated.is_valid:
            await self.conversations.mark_waiting_confirmation(user.id, draft.id, doubtful_fields)
            await self.session.flush()
            return self._build_confirmation_reply(draft, doubtful_fields)

        await self.conversations.mark_waiting_for_draft(user.id, draft.id, draft.last_prompt_key or "")
        await self.session.flush()
        return self._reply_for_field(draft.last_prompt_key, self.draft_completion.next_prompt(draft))

    async def _handle_draft_turn(self, user, draft, text: str, now, context: dict) -> str | TelegramReply:
        intent = await self.gemini.classify_text_intent(text)
        query_reply = await self.queries.handle_intent(intent, user)
        if query_reply is not None:
            return self._reply_for_field(
                draft.last_prompt_key,
                f"{query_reply}\n\n{draft_resumed(draft.last_prompt_key or '')}",
            )

        turn = await self.draft_completion.apply_turn(
            draft,
            text,
            now,
            expected_field=context.get("field_name") or draft.last_prompt_key,
        )
        if turn.turn_type in {"cancel", "restart"}:
            draft.status = "cancelled"
            await self.conversations.clear(user.id)
            await self.session.flush()
            return clear_keyboard_reply("Cancelé el borrador actual.")

        if turn.validated.is_valid:
            doubtful_fields = self._determine_doubtful_fields(draft.extracted_payload_json, turn.validated.payload)
            await self.conversations.mark_waiting_confirmation(user.id, draft.id, doubtful_fields)
            await self.session.flush()
            return self._build_confirmation_reply(draft, doubtful_fields)

        if not turn.understood:
            retry_count = int(context.get("retry_count", 0)) + 1
            await self.conversations.set_retry_count(user.id, retry_count)
            await self.session.flush()
            return self._reply_for_field(
                draft.last_prompt_key,
                self.draft_completion.clarification_prompt(draft, retry_count),
            )

        await self.conversations.mark_waiting_for_draft(user.id, draft.id, draft.last_prompt_key or "")
        await self.session.flush()
        return self._reply_for_field(draft.last_prompt_key, self.draft_completion.next_prompt(draft))

    async def _handle_confirmation_turn(self, user, draft, text: str, now, context: dict) -> str | TelegramReply:
        intent = await self.gemini.classify_text_intent(text)
        query_reply = await self.queries.handle_intent(intent, user)
        if query_reply is not None:
            return self._build_confirmation_reply(
                draft,
                list(context.get("doubtful_fields", []) or []),
                prefix=query_reply,
            )

        if self._is_confirmation(text):
            normalized = self.normalizer.normalize(draft.extracted_payload_json, now)
            validated = self.validator.validate(normalized)
            if validated.is_valid:
                lot = await self.inventory.create_lot(user.id, validated.payload, user.timezone)
                draft.status = "completed"
                await self.conversations.clear(user.id)
                return clear_keyboard_reply(
                    registration_success(
                        lot.item_name,
                        lot.quantity,
                        lot.unit,
                        lot.expires_on.isoformat() if lot.expires_on else None,
                    )
                )

        if self._is_rejection(text):
            await self.conversations.mark_waiting_for_slot_selection(user.id, draft.id)
            await self.session.flush()
            return correction_slot_reply(correction_slot_prompt())

        turn = await self.draft_completion.apply_turn(draft, text, now, forced_turn_type="correction")
        await self.session.flush()
        if turn.validated.is_valid:
            doubtful_fields = self._determine_doubtful_fields(draft.extracted_payload_json, turn.validated.payload)
            await self.conversations.mark_waiting_confirmation(user.id, draft.id, doubtful_fields)
            return self._build_confirmation_reply(draft, doubtful_fields)
        if turn.understood:
            await self.conversations.mark_waiting_for_draft(user.id, draft.id, draft.last_prompt_key or "")
            return self._reply_for_field(draft.last_prompt_key, self.draft_completion.next_prompt(draft))
        await self.conversations.mark_waiting_for_slot_selection(user.id, draft.id)
        return correction_slot_reply("No entendí esa corrección. Elige qué quieres corregir o cancela.")

    @staticmethod
    def _is_confirmation(text: str) -> bool:
        normalized = text.strip().lower()
        return normalized in {"si", "sí", "ok", "dale", "confirmo", "correcto", "listo", "sí, guardar"}

    @staticmethod
    def _is_rejection(text: str) -> bool:
        normalized = text.strip().lower()
        return normalized in {"no", "corregir", "corrijo", "me equivoque", "me equivoqué"}

    @staticmethod
    def _is_cancel(text: str) -> bool:
        return text.strip().lower() in {"cancelar", "/cancelar", "cancel"}

    @staticmethod
    def _is_restart(text: str) -> bool:
        normalized = text.strip().lower()
        return normalized in {"volver a empezar", "empezar de nuevo", "volver a iniciar"}

    def _build_confirmation_reply(
        self,
        draft,
        doubtful_fields: list[str],
        *,
        prefix: str | None = None,
    ) -> TelegramReply:
        text = self._build_confirmation_text(draft, {"doubtful_fields": doubtful_fields})
        if prefix:
            text = f"{prefix}\n\n{text}"
        if len(doubtful_fields) == 1:
            field_name = doubtful_fields[0]
            if field_name == "unit":
                return unit_reply(text)
            if field_name == "expires_on":
                return date_reply(text)
            return yes_no_cancel_reply(text)
        return confirmation_reply(text)

    def _build_confirmation_text(self, draft, context: dict) -> str:
        doubtful_fields = list(context.get("doubtful_fields", []) or [])
        payload = draft.validated_payload_json or {}
        if len(doubtful_fields) == 1:
            field_name = doubtful_fields[0]
            value = payload.get(field_name) or draft.extracted_payload_json.get(field_name)
            if field_name == "expires_on" and value:
                value = str(value)
            if value not in (None, "", []):
                return slot_confirmation(field_name, str(value))
        return draft_confirmation_from_draft(draft)

    @staticmethod
    def _can_auto_persist(extracted: dict, validated_payload: dict, doubtful_fields: list[str]) -> bool:
        required_fields = ("item_name", "quantity")
        if any(extracted.get(field) in (None, "", []) for field in required_fields):
            return False
        if extracted.get("unit") in (None, "", []) and not has_explicit_container(extracted.get("item_name")):
            return False
        if extracted.get("expires_on") in (None, "", []) and extracted.get("best_before_on") in (None, "", []):
            return False
        return not doubtful_fields and bool(validated_payload)

    @staticmethod
    def _determine_doubtful_fields(extracted: dict, validated_payload: dict) -> list[str]:
        doubtful_fields: list[str] = []
        if (
            validated_payload.get("unit")
            and extracted.get("unit") in (None, "", [])
            and not has_explicit_container(extracted.get("item_name"))
        ):
            doubtful_fields.append("unit")
        if validated_payload.get("item_name") and extracted.get("item_name") in (None, "", []):
            doubtful_fields.append("item_name")
        if validated_payload.get("quantity") is not None and extracted.get("quantity") is None:
            doubtful_fields.append("quantity")
        if validated_payload.get("expires_on") and extracted.get("expires_on") in (None, "", []) and extracted.get(
            "best_before_on"
        ) in (None, "", []):
            doubtful_fields.append("expires_on")
        return doubtful_fields

    @staticmethod
    def _reply_for_field(field_name: str | None, text: str) -> TelegramReply:
        if field_name == "unit":
            return unit_reply(text)
        if field_name == "expires_on":
            return date_reply(text)
        return text_reply(text)

    async def _recover_or_reject_stray_confirmation(self, user, text: str, now) -> TelegramReply | None:
        if not (self._is_confirmation(text) or self._is_rejection(text)):
            return None

        draft = await self.drafts.get_pending_by_user(user.id)
        if (
            draft is None
            or draft.status != "pending"
            or draft.missing_fields_json
            or not draft.validated_payload_json
        ):
            return clear_keyboard_reply(
                "No tengo un registro pendiente por confirmar. Dime qué quieres guardar."
            )

        doubtful_fields = self._determine_doubtful_fields(
            draft.extracted_payload_json,
            draft.validated_payload_json,
        )
        await self.conversations.mark_waiting_confirmation(user.id, draft.id, doubtful_fields)
        await self.session.flush()

        if self._is_confirmation(text):
            return await self._handle_confirmation_turn(
                user,
                draft,
                text,
                now,
                {"doubtful_fields": doubtful_fields},
            )

        await self.conversations.mark_waiting_for_slot_selection(user.id, draft.id)
        await self.session.flush()
        return correction_slot_reply(correction_slot_prompt())


def draft_confirmation_from_draft(draft) -> str:
    payload = draft.validated_payload_json
    return draft_confirmation(
        payload.get("item_name", "el alimento"),
        float(payload.get("quantity", 0) or 0),
        payload.get("unit", "unidad"),
        payload.get("expires_on"),
    )
