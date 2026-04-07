import re
from dataclasses import dataclass
from datetime import datetime

from app.db.models.draft import Draft
from app.db.repositories.drafts import DraftRepository
from app.domain.enums import DraftStatus
from app.domain.rules.quantities import extract_containerized_item_name, extract_quantity, normalize_unit
from app.services.ingestion.normalization_service import NormalizationService
from app.services.ingestion.validation_service import ValidationService
from app.services.llm.gemini_client import GeminiClient
from app.templates.telegram_messages import draft_clarification, draft_question, retry_prompt


@dataclass(slots=True)
class DraftTurnResult:
    validated: object
    understood: bool
    turn_type: str
    changed_fields: list[str]
    doubtful_fields: list[str]
    explicit_fields: list[str]


class DraftCompletionService:
    FIELD_ALIASES: dict[str, str] = {
        "producto": "item_name",
        "alimento": "item_name",
        "cantidad": "quantity",
        "unidad": "unit",
        "fecha": "expires_on",
        "vencimiento": "expires_on",
        "ubicación": "storage_location",
        "ubicacion": "storage_location",
        "nota": "notes",
        "notas": "notes",
    }

    def __init__(self, drafts: DraftRepository) -> None:
        self.drafts = drafts
        self.normalizer = NormalizationService()
        self.validator = ValidationService()
        self.gemini = GeminiClient()

    async def create_draft(self, user_id, raw_input_text: str, extracted_payload: dict, now: datetime) -> Draft:
        normalized = self.normalizer.normalize(extracted_payload, now)
        validated = self.validator.validate(normalized)
        draft = Draft(
            user_id=user_id,
            status=DraftStatus.PENDING.value,
            raw_input_text=raw_input_text,
            extracted_payload_json=extracted_payload,
            validated_payload_json=self._serialize_payload(validated.payload),
            missing_fields_json=validated.missing_fields,
            last_prompt_key=validated.missing_fields[0] if validated.missing_fields else None,
        )
        return await self.drafts.create(draft)

    async def apply_turn(
        self,
        draft: Draft,
        text: str,
        now: datetime,
        *,
        expected_field: str | None = None,
        forced_turn_type: str | None = None,
    ) -> DraftTurnResult:
        interpretation = await self._interpret_turn(
            draft,
            text,
            expected_field or draft.last_prompt_key,
            forced_turn_type,
        )

        original_extracted = dict(draft.extracted_payload_json)
        extracted = dict(original_extracted)
        for key, value in interpretation["slot_updates"].items():
            if value not in (None, "", []):
                extracted[key] = value

        normalized = self.normalizer.normalize(extracted, now)
        validated = self.validator.validate(normalized)
        should_backfill_inferred_unit = any(
            key in interpretation["slot_updates"] for key in ("item_name", "quantity", "unit")
        )
        if (
            extracted.get("unit") is None
            and validated.payload.get("unit") is not None
            and should_backfill_inferred_unit
        ):
            extracted["unit"] = validated.payload["unit"]

        draft.extracted_payload_json = extracted
        draft.validated_payload_json = self._serialize_payload(validated.payload)
        draft.missing_fields_json = validated.missing_fields
        draft.last_prompt_key = validated.missing_fields[0] if validated.missing_fields else None
        # Keep the draft pending until the user explicitly confirms and the lot is persisted.
        draft.status = DraftStatus.PENDING.value

        changed_fields = [
            key
            for key, value in extracted.items()
            if original_extracted.get(key) != value and value not in (None, "", [])
        ]
        understood = bool(changed_fields) or interpretation["turn_type"] in {"confirm", "cancel", "restart"}
        return DraftTurnResult(
            validated=validated,
            understood=understood,
            turn_type=str(interpretation["turn_type"]),
            changed_fields=changed_fields,
            doubtful_fields=list(interpretation["doubtful_fields"]),
            explicit_fields=list(interpretation["explicit_fields"]),
        )

    async def apply_answer(self, draft: Draft, text: str, now: datetime):
        result = await self.apply_turn(draft, text, now, forced_turn_type="answer_field")
        return result.validated, result.understood

    async def apply_correction(self, draft: Draft, text: str, now: datetime):
        result = await self.apply_turn(draft, text, now, forced_turn_type="correction")
        return result.validated, result.understood

    @staticmethod
    def next_prompt(draft: Draft) -> str:
        return draft_question(draft.last_prompt_key or "")

    @staticmethod
    def clarification_prompt(draft: Draft, retry_count: int = 0) -> str:
        if retry_count > 0:
            return retry_prompt(draft.last_prompt_key or "", retry_count)
        return draft_clarification(draft.last_prompt_key or "")

    @classmethod
    def slot_from_label(cls, text: str) -> str | None:
        return cls.FIELD_ALIASES.get(text.strip().lower())

    @staticmethod
    def _serialize_payload(payload: dict) -> dict:
        return {
            key: value.isoformat() if hasattr(value, "isoformat") else value for key, value in payload.items()
        }

    async def _interpret_turn(
        self,
        draft: Draft,
        text: str,
        expected_field: str | None,
        forced_turn_type: str | None = None,
    ) -> dict:
        stripped = text.strip()
        lower_text = stripped.lower()

        local_updates = self._parse_all_slots(stripped, expected_field)
        ai_turn: dict = {}
        if (
            forced_turn_type == "answer_field"
            and expected_field
            and local_updates
            and not self._looks_like_correction(lower_text)
        ):
            ai_turn = {}
        elif forced_turn_type == "answer_field" and expected_field and not local_updates:
            ai_turn = {
                "turn_type": "answer_field",
                "slot_updates": await self.gemini.complete_draft_field(
                    expected_field,
                    stripped,
                    dict(draft.extracted_payload_json),
                ),
                "doubtful_fields": [],
                "explicit_fields": [],
            }
        else:
            ai_turn = await self.gemini.analyze_draft_turn(
                stripped,
                dict(draft.extracted_payload_json),
                expected_field,
            )
        slot_updates = dict(local_updates)

        ai_slot_updates = ai_turn.get("slot_updates") if isinstance(ai_turn.get("slot_updates"), dict) else {}
        for key, value in ai_slot_updates.items():
            if value not in (None, "", []):
                slot_updates[key] = value

        if not slot_updates and (
            expected_field in {"item_name", "expires_on"} or self._looks_like_full_turn(lower_text)
        ):
            extracted = await self.gemini.extract_inventory(stripped)
            for key, value in extracted.items():
                if value not in (None, "", []):
                    slot_updates[key] = value

        if forced_turn_type:
            turn_type = forced_turn_type
        else:
            turn_type = str(
                ai_turn.get("turn_type")
                or self._heuristic_turn_type(lower_text, expected_field, slot_updates)
            )

        explicit_fields = ai_turn.get("explicit_fields") if isinstance(ai_turn.get("explicit_fields"), list) else []
        if not explicit_fields:
            explicit_fields = [key for key, value in slot_updates.items() if value not in (None, "", [])]
        doubtful_fields = ai_turn.get("doubtful_fields") if isinstance(ai_turn.get("doubtful_fields"), list) else []

        if expected_field and expected_field in slot_updates and expected_field not in explicit_fields:
            explicit_fields.append(expected_field)

        if turn_type == "unknown" and slot_updates:
            turn_type = "correction" if self._looks_like_correction(lower_text) else "answer_field"

        if self._looks_like_rejection_only(lower_text) and not slot_updates:
            turn_type = "correction"

        return {
            "turn_type": turn_type,
            "slot_updates": slot_updates,
            "doubtful_fields": doubtful_fields,
            "explicit_fields": explicit_fields,
            "cancel_requested": bool(ai_turn.get("cancel_requested")),
            "restart_requested": bool(ai_turn.get("restart_requested")),
        }

    def _parse_all_slots(self, text: str, expected_field: str | None) -> dict:
        payload: dict[str, str | float] = {}
        lowered = text.lower()
        containerized_item_name = extract_containerized_item_name(lowered)

        quantity = extract_quantity(text)
        if quantity is not None:
            payload["quantity"] = quantity

        unit_match = re.search(r"\b(kg|kilo|kilos|g|gramos|l|litro|litros|unidad|unidades)\b", lowered)
        if unit_match:
            unit = normalize_unit(unit_match.group(1))
            if unit:
                payload["unit"] = unit
        elif containerized_item_name:
            payload["unit"] = "unidad"

        if containerized_item_name:
            payload["item_name"] = containerized_item_name

        if expected_field == "item_name" and not payload.get("item_name"):
            cleaned_name = re.sub(
                r"^(?:no[, ]+)?(?:eran|era|es|son|quise decir|me refer[ií]a a|me equivoqu[ée],?\s*)(?:que\s+)?",
                "",
                text,
                flags=re.IGNORECASE,
            ).strip(" .")
            if cleaned_name and extract_quantity(cleaned_name) is None:
                payload["item_name"] = cleaned_name

        location_match = re.search(
            r"\b(?:en|para|va en|gu[aá]rdalo en|guardarlo en)\s+([a-záéíóúñ0-9 ]{3,60})$",
            lowered,
        )
        if location_match:
            payload["storage_location"] = location_match.group(1).strip()

        if expected_field == "notes":
            cleaned_notes = text.strip()
            if cleaned_notes and cleaned_notes.lower() not in {"sin nota", "ninguna"}:
                payload["notes"] = cleaned_notes

        if expected_field == "storage_location" and "storage_location" not in payload:
            cleaned_location = text.strip()
            if cleaned_location and len(cleaned_location) <= 64:
                payload["storage_location"] = cleaned_location

        if expected_field == "expires_on" and "expires_on" not in payload:
            payload["expires_on"] = text.strip()

        if expected_field == "unit" and "unit" not in payload:
            unit = normalize_unit(text)
            if unit:
                payload["unit"] = unit

        return payload

    @staticmethod
    def _looks_like_correction(text: str) -> bool:
        return any(
            fragment in text
            for fragment in (
                "eran ",
                "era ",
                "quise decir",
                "me equivo",
                "no son",
                "no es",
                "no vence",
                "corrijo",
            )
        )

    @staticmethod
    def _looks_like_rejection_only(text: str) -> bool:
        return text.strip() in {"no", "corregir", "corrijo", "me equivoqué", "me equivoque"}

    @staticmethod
    def _looks_like_full_turn(text: str) -> bool:
        return any(fragment in text for fragment in (" vence", " caduca", " guarda", " tengo ", " compré ", " compre "))

    @classmethod
    def _heuristic_turn_type(cls, lower_text: str, expected_field: str | None, slot_updates: dict) -> str:
        if lower_text in {"sí", "si", "ok", "dale", "confirmo", "listo"}:
            return "confirm"
        if lower_text in {"cancelar", "cancel", "/cancelar"}:
            return "cancel"
        if "volver a empezar" in lower_text or "empecemos de nuevo" in lower_text:
            return "restart"
        if cls._looks_like_correction(lower_text):
            return "correction"
        if slot_updates or expected_field:
            return "answer_field"
        return "unknown"
