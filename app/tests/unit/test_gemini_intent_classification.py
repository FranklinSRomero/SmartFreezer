import pytest

from app.core.config import get_settings
from app.services.llm.gemini_client import GeminiClient


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "text, expected",
    [
        ("¿Qué tengo en el congelador?", "query_inventory"),
        ("¿Qué recordatorios tengo esta semana?", "query_upcoming_reminders"),
        ("¿Qué vence pronto?", "query_expiring_inventory"),
        ("¿Tengo borradores pendientes?", "query_pending_drafts"),
        ("¿Qué cocino hoy?", "recommend_meal"),
        ("¿Qué puedo cocinar hoy?", "recommend_meal"),
        ("Hola", "help"),
        ("Que paso?", "help"),
    ],
)
async def test_classify_text_intent_understands_natural_queries(
    monkeypatch: pytest.MonkeyPatch,
    text: str,
    expected: str,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    client = GeminiClient()
    intent = await client.classify_text_intent(text)

    assert intent == expected
    get_settings.cache_clear()
