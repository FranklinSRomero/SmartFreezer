import json
import re
from datetime import date

from app.schemas.llm import ExtractedInventoryPayload


class LLMParser:
    def parse_extract_response(self, payload: dict | list | str | None) -> ExtractedInventoryPayload:
        normalized_payload = self._normalize_payload(payload)
        return ExtractedInventoryPayload.model_validate(normalized_payload)

    def maybe_parse_date(self, raw_value: str | None) -> date | None:
        if not raw_value:
            return None
        try:
            return date.fromisoformat(raw_value)
        except ValueError:
            return None

    def _normalize_payload(self, payload: dict | list | str | None) -> dict:
        if payload is None:
            return {}
        if isinstance(payload, dict):
            return payload
        if isinstance(payload, list):
            for item in payload:
                if isinstance(item, dict):
                    return item
            return {}
        if isinstance(payload, str):
            cleaned = payload.strip()
            try:
                parsed = json.loads(cleaned)
            except json.JSONDecodeError:
                fenced_match = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, flags=re.DOTALL)
                if fenced_match:
                    return self._normalize_payload(fenced_match.group(1))
                object_match = re.search(r"\{.*\}|\[.*\]", cleaned, flags=re.DOTALL)
                if object_match:
                    return self._normalize_payload(object_match.group(0))
                return {}
            return self._normalize_payload(parsed)
        return {}
