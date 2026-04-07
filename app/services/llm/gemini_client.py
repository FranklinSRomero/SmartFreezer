import json
import logging
import re
from base64 import b64encode
from collections.abc import Awaitable, Callable, Sequence

import httpx

from app.core.config import get_settings
from app.domain.rules.quantities import extract_containerized_item_name
from app.services.llm.parser import LLMParser
from app.services.llm.prompt_builder import (
    build_draft_completion_prompt,
    build_draft_turn_prompt,
    build_extraction_prompt,
    build_intent_prompt,
    build_recommendation_prompt,
    build_recommendation_text_prompt,
)
from app.services.llm.skills import get_task_skill

logger = logging.getLogger(__name__)


class GeminiClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.parser = LLMParser()

    async def extract_inventory(self, text: str) -> dict:
        if not self.settings.gemini_api_key:
            return self._heuristic_extract(text)

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
        )
        payload = self._build_payload(
            task_name="extract_inventory",
            parts=[{"text": build_extraction_prompt(text)}],
            response_mime_type="application/json",
        )
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                body = await self._post_generate_content(client, url, payload)
            text_response = self._extract_candidate_text(body)
            parsed = self.parser.parse_extract_response(text_response).model_dump()
            if not any(parsed.values()):
                logger.warning("Gemini extraction returned no usable fields; falling back to heuristic parsing.")
                return self._heuristic_extract(text)
            return parsed
        except httpx.HTTPError:
            logger.exception("Gemini extraction failed; falling back to heuristic parsing.")
            return self._heuristic_extract(text)

    async def generate_recommendation(self, snapshot: Sequence[dict]) -> list[str]:
        if not self.settings.gemini_api_key:
            return self._fallback_recommendation_lines(snapshot)

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
        )
        payload = self._build_payload(
            task_name="recommend_meal",
            parts=[{"text": build_recommendation_prompt(list(snapshot))}],
            response_mime_type="application/json",
        )
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                body = await self._post_generate_content(client, url, payload)
            return json.loads(self._extract_candidate_text(body))
        except (httpx.HTTPError, json.JSONDecodeError):
            logger.exception("Gemini recommendation failed; using deterministic fallback suggestions.")
            return self._fallback_recommendation_lines(snapshot)

    async def generate_recommendation_text(
        self,
        snapshot: Sequence[dict],
        on_partial_text: Callable[[str], Awaitable[None]] | None = None,
    ) -> str:
        if not self.settings.gemini_api_key:
            return self._fallback_recommendation_text(snapshot)

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:streamGenerateContent?alt=sse&key={self.settings.gemini_api_key}"
        )
        payload = self._build_payload(
            task_name="recommend_meal_text",
            parts=[{"text": build_recommendation_text_prompt(list(snapshot))}],
            temperature=0.4,
        )
        accumulated = ""
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                async with client.stream("POST", url, json=payload) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        parsed_line = line.strip()
                        if not parsed_line.startswith("data:"):
                            continue
                        data = parsed_line[5:].strip()
                        if not data or data == "[DONE]":
                            continue
                        chunk = self._extract_candidate_text(json.loads(data))
                        if not chunk:
                            continue
                        accumulated += chunk
                        if on_partial_text is not None:
                            await on_partial_text(accumulated)
            text = accumulated.strip()
            if text:
                return text
            return self._fallback_recommendation_text(snapshot)
        except (httpx.HTTPError, json.JSONDecodeError):
            logger.exception("Gemini recommendation streaming failed; using deterministic fallback suggestions.")
            return self._fallback_recommendation_text(snapshot)

    async def transcribe_audio(self, audio_bytes: bytes, mime_type: str) -> str:
        if not self.settings.gemini_api_key:
            return ""

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
        )
        payload = self._build_payload(
            task_name="transcribe_audio",
            parts=[
                {
                    "text": (
                        "Transcribe exactly the spoken words in this audio in the original language. "
                        "Be especially careful with quantities, units, product names, and date expressions such as "
                        "'mañana', 'pasado mañana', '20 de abril' or 'la próxima semana'. "
                        "Do not normalize, summarize, translate, or omit temporal phrases. "
                        "Return only the transcript text. "
                        "If the speech is unintelligible, return an empty string."
                    )
                },
                {
                    "inline_data": {
                        "mime_type": mime_type,
                        "data": b64encode(audio_bytes).decode("ascii"),
                    }
                },
            ],
            temperature=0,
        )
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                body = await self._post_generate_content(client, url, payload)
            return self._extract_candidate_text(body).strip()
        except httpx.HTTPError:
            logger.exception("Gemini audio transcription failed.")
            return ""

    async def complete_draft_field(self, field_name: str, user_text: str, current_payload: dict) -> dict:
        if not self.settings.gemini_api_key:
            return {}

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
        )
        payload = self._build_payload(
            task_name="complete_draft_field",
            parts=[
                {
                    "text": build_draft_completion_prompt(
                        field_name=field_name,
                        user_text=user_text,
                        current_payload=current_payload,
                    )
                }
            ],
            response_mime_type="application/json",
            temperature=0,
        )
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                body = await self._post_generate_content(client, url, payload)
            parsed = self.parser._normalize_payload(self._extract_candidate_text(body))
            if not isinstance(parsed, dict):
                return {}
            return parsed
        except httpx.HTTPError:
            logger.exception("Gemini draft completion failed.")
            return {}

    async def analyze_draft_turn(self, user_text: str, current_payload: dict, expected_field: str | None) -> dict:
        if not self.settings.gemini_api_key:
            return self._heuristic_draft_turn(user_text, expected_field)

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
        )
        payload = self._build_payload(
            task_name="analyze_draft_turn",
            parts=[
                {
                    "text": build_draft_turn_prompt(
                        user_text=user_text,
                        current_payload=current_payload,
                        expected_field=expected_field,
                    )
                }
            ],
            response_mime_type="application/json",
            temperature=0,
        )
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                body = await self._post_generate_content(client, url, payload)
            parsed = self.parser._normalize_payload(self._extract_candidate_text(body))
            if not isinstance(parsed, dict):
                return self._heuristic_draft_turn(user_text, expected_field)
            if not parsed.get("turn_type"):
                parsed["turn_type"] = self._heuristic_draft_turn(user_text, expected_field).get("turn_type", "unknown")
            parsed.setdefault("slot_updates", {})
            parsed.setdefault("doubtful_fields", [])
            parsed.setdefault("explicit_fields", [])
            parsed.setdefault("cancel_requested", False)
            parsed.setdefault("restart_requested", False)
            return parsed
        except httpx.HTTPError:
            logger.exception("Gemini draft-turn analysis failed; using heuristic fallback.")
            return self._heuristic_draft_turn(user_text, expected_field)

    async def classify_text_intent(self, text: str) -> str:
        if not self.settings.gemini_api_key:
            return self._heuristic_intent(text)

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
        )
        payload = self._build_payload(
            task_name="classify_intent",
            parts=[{"text": build_intent_prompt(text)}],
            response_mime_type="application/json",
            temperature=0,
        )
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                body = await self._post_generate_content(client, url, payload)
            parsed = self.parser._normalize_payload(self._extract_candidate_text(body))
            intent = parsed.get("intent") if isinstance(parsed, dict) else None
            allowed = {
                "register_inventory",
                "query_inventory",
                "query_upcoming_reminders",
                "query_expiring_inventory",
                "query_pending_drafts",
                "recommend_meal",
                "help",
                "unknown",
            }
            if intent in allowed:
                return str(intent)
            return self._heuristic_intent(text)
        except httpx.HTTPError:
            logger.exception("Gemini intent classification failed; using heuristic fallback.")
            return self._heuristic_intent(text)

    def _heuristic_extract(self, text: str) -> dict:
        cleaned = text.strip().lower()
        quantity_match = re.search(r"(\d+(?:[.,]\d+)?)", cleaned)
        quantity = float(quantity_match.group(1).replace(",", ".")) if quantity_match else None

        unit_match = re.search(r"\b(kg|kilo|kilos|g|gramos|l|litro|litros|unidad|unidades)\b", cleaned)
        unit = unit_match.group(1) if unit_match else None

        item_name = extract_containerized_item_name(cleaned)
        item_match = re.search(r"(?:de|del)\s+([a-záéíóúñ ]+?)(?:\s+que|\s+con|\s*$)", cleaned)
        if item_name:
            unit = unit or "unidad"
        elif item_match:
            item_name = item_match.group(1).strip()
        elif not quantity_match:
            item_name = cleaned

        relative_expiry = None
        for marker in ("pasado mañana", "pasado manana", "mañana", "manana", "hoy"):
            if marker in cleaned:
                relative_expiry = marker
                break

        return {
            "item_name": item_name,
            "quantity": quantity,
            "unit": unit,
            "expires_on": relative_expiry,
            "best_before_on": None,
            "frozen_on": None,
            "storage_location": None,
            "notes": None,
        }

    def _heuristic_draft_turn(self, user_text: str, expected_field: str | None) -> dict:
        normalized = user_text.strip().lower()
        if normalized in {"sí", "si", "ok", "dale", "confirmo", "listo"}:
            turn_type = "confirm"
        elif normalized in {"cancelar", "cancel", "/cancelar"}:
            turn_type = "cancel"
        elif "volver a empezar" in normalized or "empecemos de nuevo" in normalized:
            turn_type = "restart"
        elif any(
            fragment in normalized
            for fragment in ("eran ", "quise decir", "me equivo", "no son", "no es", "no vence", "corrijo")
        ):
            turn_type = "correction"
        elif expected_field:
            turn_type = "answer_field"
        else:
            turn_type = "unknown"

        slot_updates = self._heuristic_extract(user_text)
        explicit_fields = [key for key, value in slot_updates.items() if value not in (None, "", [])]
        if turn_type not in {"answer_field", "correction"}:
            slot_updates = {}
            explicit_fields = []
        return {
            "turn_type": turn_type,
            "slot_updates": slot_updates,
            "doubtful_fields": [],
            "explicit_fields": explicit_fields,
            "cancel_requested": turn_type == "cancel",
            "restart_requested": turn_type == "restart",
        }

    async def _post_generate_content(self, client: httpx.AsyncClient, url: str, payload: dict) -> dict:
        response = await client.post(url, json=payload)
        response.raise_for_status()
        return response.json()

    @staticmethod
    def _build_payload(
        task_name: str,
        parts: list[dict],
        response_mime_type: str | None = None,
        temperature: float | None = None,
    ) -> dict:
        skill = get_task_skill(task_name)
        generation_config: dict[str, str | float] = {}
        resolved_response_mime_type = skill.response_mime_type if response_mime_type is None else response_mime_type
        resolved_temperature = skill.temperature if temperature is None else temperature
        if resolved_response_mime_type is not None:
            generation_config["responseMimeType"] = resolved_response_mime_type
        generation_config["temperature"] = resolved_temperature

        payload = {
            "systemInstruction": {
                "parts": [{"text": skill.system_instruction}],
            },
            "contents": [{"parts": parts}],
        }
        if generation_config:
            payload["generationConfig"] = generation_config
        return payload

    @staticmethod
    def _extract_candidate_text(body: dict) -> str:
        candidates = body.get("candidates") or []
        if not candidates:
            return ""
        content = candidates[0].get("content") or {}
        parts = content.get("parts") or []
        if not parts:
            return ""
        first_part = parts[0] or {}
        return str(first_part.get("text") or "")

    @staticmethod
    def _heuristic_intent(text: str) -> str:
        normalized = text.strip().lower()
        if any(
            fragment in normalized
            for fragment in (
                "ayuda",
                "help",
                "qué puedes hacer",
                "que puedes hacer",
                "hola",
                "buenas",
                "qué pasó",
                "que paso",
                "qué haces",
                "que haces",
            )
        ):
            return "help"
        if any(
            fragment in normalized
            for fragment in (
                "recomiénd",
                "recomiend",
                "qué cocino",
                "que cocino",
                "qué preparo",
                "que preparo",
                "qué puedo cocinar",
                "que puedo cocinar",
            )
        ):
            return "recommend_meal"
        if any(
            fragment in normalized
            for fragment in (
                "recordatorio",
                "recordatorios",
                "me recuerdas",
                "próximos recordatorios",
                "proximos recordatorios",
            )
        ):
            return "query_upcoming_reminders"
        if any(fragment in normalized for fragment in ("vence", "vencen", "vencimiento", "caduca", "caducan")):
            return "query_expiring_inventory"
        if any(fragment in normalized for fragment in ("borrador", "borradores", "pendiente", "pendientes")):
            return "query_pending_drafts"
        if any(fragment in normalized for fragment in ("inventario", "qué tengo", "que tengo", "qué hay", "que hay")):
            return "query_inventory"
        return "register_inventory"

    @staticmethod
    def _fallback_recommendation_lines(snapshot: Sequence[dict]) -> list[str]:
        top_items = [item["item_name"] for item in snapshot[:3]]
        if not top_items:
            return ["No tienes suficientes ingredientes activos para recomendar una comida."]
        return [
            f"Salteado rápido de {' y '.join(top_items[:2])}",
            f"Sopa casera con {' y '.join(top_items[:3])}",
            f"Tazón al horno con {top_items[0]}",
        ]

    @classmethod
    def _fallback_recommendation_text(cls, snapshot: Sequence[dict]) -> str:
        return "Sugerencias de comida:\n" + "\n".join(
            f"- {line}" for line in cls._fallback_recommendation_lines(snapshot)
        )
