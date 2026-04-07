from app.services.llm.parser import LLMParser


def test_parse_extract_response_accepts_list_payload() -> None:
    parser = LLMParser()

    payload = parser.parse_extract_response(
        [{"item_name": "pollo", "quantity": 2, "unit": "kg", "expires_on": "2026-04-08"}]
    )

    assert payload.item_name == "pollo"
    assert payload.quantity == 2


def test_parse_extract_response_accepts_fenced_json() -> None:
    parser = LLMParser()

    payload = parser.parse_extract_response(
        '```json\n{"item_name":"carne","quantity":1,"unit":"kg","expires_on":"2026-04-10"}\n```'
    )

    assert payload.item_name == "carne"
    assert payload.unit == "kg"
