from uuid import UUID

from app.schemas.common import TimestampedModel


class DraftResponse(TimestampedModel):
    user_id: UUID
    draft_type: str
    status: str
    missing_fields_json: list[str]
    raw_input_text: str
    extracted_payload_json: dict
    validated_payload_json: dict
    last_prompt_key: str | None
