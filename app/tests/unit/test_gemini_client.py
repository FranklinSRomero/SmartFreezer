import pytest

from app.core.config import get_settings
from app.services.llm.gemini_client import GeminiClient
from app.services.llm.skills import get_task_skill


@pytest.mark.asyncio
async def test_heuristic_extract_without_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    client = GeminiClient()

    payload = await client.extract_inventory("Guarda 2 kg de pollo que vencen mañana")

    assert payload["item_name"] == "pollo"
    assert payload["quantity"] == 2.0
    assert payload["unit"] == "kg"
    assert payload["expires_on"] == "mañana"
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_heuristic_extract_preserves_explicit_container_as_unit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    client = GeminiClient()

    payload = await client.extract_inventory("Guarda 5 paquetes de papas que vencen mañana")

    assert payload["item_name"] == "paquetes de papas"
    assert payload["quantity"] == 5.0
    assert payload["unit"] == "unidad"
    assert payload["expires_on"] == "mañana"
    get_settings.cache_clear()


def test_build_payload_uses_task_skill_system_instruction() -> None:
    payload = GeminiClient._build_payload("classify_intent", parts=[{"text": "hola"}])

    assert payload["systemInstruction"]["parts"][0]["text"] == get_task_skill("classify_intent").system_instruction
    assert payload["generationConfig"]["responseMimeType"] == "application/json"
    assert payload["generationConfig"]["temperature"] == 0


def test_build_payload_includes_task_specific_system_instruction() -> None:
    payload = GeminiClient._build_payload(
        task_name="classify_intent",
        parts=[{"text": "hola"}],
        response_mime_type="application/json",
        temperature=0,
    )

    assert payload["systemInstruction"]["parts"][0]["text"]
    assert payload["contents"][0]["parts"] == [{"text": "hola"}]
    assert payload["generationConfig"]["responseMimeType"] == "application/json"
    assert payload["generationConfig"]["temperature"] == 0


@pytest.mark.asyncio
async def test_analyze_draft_turn_falls_back_without_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    client = GeminiClient()
    payload = await client.analyze_draft_turn("no son 2, son 30 huevos", {"item_name": "huevos"}, "quantity")

    assert payload["turn_type"] in {"correction", "answer_field"}
    assert isinstance(payload["slot_updates"], dict)
    assert payload["slot_updates"].get("quantity") == 2.0
    get_settings.cache_clear()
