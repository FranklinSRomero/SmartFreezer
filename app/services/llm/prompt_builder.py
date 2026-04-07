def build_extraction_prompt(text: str) -> str:
    return (
        "Extract freezer inventory data from this user message. "
        "Return JSON only with keys item_name, quantity, unit, expires_on, best_before_on, frozen_on, "
        "storage_location, notes. "
        "Do not invent missing facts. "
        "If the user gives a countable item such as eggs and a quantity without a unit, you may set unit to "
        "'unidad'. "
        "If the user explicitly mentions a container such as paquete, bolsa, costal or caja, keep that "
        "container in item_name and you may set unit to 'unidad'. "
        "If the item is usually measured by weight or volume and the unit is not explicit, leave unit as null. "
        "Leave unknown fields as null. Message: "
        f"{text}"
    )


def build_recommendation_prompt(snapshot: list[dict]) -> str:
    return (
        "Create 3 short meal suggestions in Spanish using only these ingredients. "
        "Respond as JSON array of strings. Inventory: "
        f"{snapshot}"
    )


def build_recommendation_text_prompt(snapshot: list[dict]) -> str:
    return (
        "Create a concise Spanish response for the user with exactly 3 meal suggestions using only these ingredients. "
        "Use this format exactly:\n"
        "Sugerencias de comida:\n"
        "- Opción 1\n"
        "- Opción 2\n"
        "- Opción 3\n"
        "Do not use JSON. Inventory: "
        f"{snapshot}"
    )


def build_draft_completion_prompt(
    field_name: str,
    user_text: str,
    current_payload: dict,
) -> str:
    return (
        "You are completing a grocery registration draft. "
        "Use only the user's reply and the current draft context. "
        "Return JSON only. "
        "Do not invent missing facts. "
        "Return only the requested field unless the user reply clearly includes the requested field "
        "plus a directly implied unit. "
        "If the requested field is item_name, strip filler phrases like 'eran', 'quise decir' or "
        "'me refería a' and return only the food name. "
        "If the requested field is expires_on and the user gives a relative phrase like 'mañana' "
        "or '3 días', preserve that user meaning instead of converting it yourself. "
        "If the reply contains a countable item with quantity, such as eggs, you may infer unit='unidad'. "
        "If the reply explicitly mentions a container such as paquete, bolsa, costal or caja, keep that "
        "container in item_name and you may infer unit='unidad'. "
        "If the reply is about a weight- or volume-based item and the unit is not explicit, keep unit null. "
        "If the reply is insufficient for the requested field, return an empty JSON object. "
        f"Requested field: {field_name}. "
        f"Current draft: {current_payload}. "
        f"User reply: {user_text}"
    )


def build_draft_turn_prompt(
    *,
    user_text: str,
    current_payload: dict,
    expected_field: str | None,
) -> str:
    return (
        "Analyze this user turn while they are filling an inventory draft. "
        "Return JSON only with keys turn_type, slot_updates, doubtful_fields, explicit_fields, "
        "cancel_requested, restart_requested. "
        "Allowed turn_type values: answer_field, correction, confirm, cancel, restart, unknown. "
        "slot_updates must be an object containing only these keys when present: item_name, quantity, unit, "
        "expires_on, best_before_on, frozen_on, storage_location, notes. "
        "If the user is correcting prior data, include only the corrected slots. "
        "If the user says a countable item with quantity, such as eggs, you may infer unit='unidad'. "
        "If the user explicitly mentions a container such as paquete, bolsa, costal or caja, keep that "
        "container in item_name and you may infer unit='unidad'. "
        "If the user only says no or me equivoqué without corrected data, use turn_type='correction' and "
        "slot_updates={} . "
        "If the user asks a side question instead of answering, use turn_type='unknown' and keep slot_updates empty. "
        "Never invent facts or convert relative dates to ISO dates. "
        f"Expected field: {expected_field}. "
        f"Current draft payload: {current_payload}. "
        f"User turn: {user_text}"
    )


def build_intent_prompt(user_text: str) -> str:
    return (
        "Classify the user's freezer assistant request. "
        "Return JSON only with one key named intent. "
        "Allowed values: register_inventory, query_inventory, query_upcoming_reminders, "
        "query_expiring_inventory, query_pending_drafts, recommend_meal, help, unknown. "
        "If the message is small talk, a greeting, or a broad request like 'qué pasó', 'hola' or "
        "'qué haces', classify it as help. "
        "If the message is answering a previously requested field or correcting a pending draft, "
        "classify it as register_inventory. "
        "Do not include any extra keys or explanation. "
        f"User message: {user_text}"
    )
