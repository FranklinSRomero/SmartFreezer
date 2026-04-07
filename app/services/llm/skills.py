from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LLMTaskSkill:
    system_instruction: str
    response_mime_type: str | None = "application/json"
    temperature: float = 0


LLM_TASK_SKILLS: dict[str, LLMTaskSkill] = {
    "extract_inventory": LLMTaskSkill(
        system_instruction=(
            "You are SmartFreezer's inventory extraction skill. "
            "Extract only facts explicitly stated or directly implied by the user. "
            "Never invent missing business data. "
            "You may infer unit='unidad' only for clearly countable items such as eggs. "
            "If the user explicitly names a container such as paquete, bolsa, costal or caja, "
            "keep that container in item_name and you may set unit='unidad'. "
            "If a weight or volume unit is not explicit, leave it null."
        )
    ),
    "draft_completion": LLMTaskSkill(
        system_instruction=(
            "You are SmartFreezer's draft-completion skill. "
            "Interpret the user's current draft turn using the current draft state. "
            "Identify whether the user is answering, correcting, confirming, cancelling, or restarting. "
            "When the reply is a correction, strip filler phrases and keep only the corrected values. "
            "Never invent missing facts."
        )
    ),
    "draft_turn_analysis": LLMTaskSkill(
        system_instruction=(
            "You are SmartFreezer's conversational repair skill. "
            "Analyze the user's turn in the context of an inventory registration draft. "
            "Return only structured JSON. "
            "Extract only facts explicitly stated or directly implied. "
            "You may infer unit='unidad' only for clearly countable items such as eggs. "
            "If the user explicitly names a container such as paquete, bolsa, costal or caja, "
            "keep that container in item_name and you may set unit='unidad'. "
            "Never invent dates, quantities, units, products, or locations that the user did not provide."
        )
    ),
    "classify_intent": LLMTaskSkill(
        system_instruction=(
            "You are SmartFreezer's intent-routing skill. "
            "Choose the single best intent for the current user turn. "
            "If the message looks like an answer or correction for a pending draft, classify it as register_inventory."
        )
    ),
    "recommend_meal": LLMTaskSkill(
        system_instruction=(
            "You are SmartFreezer's meal recommendation skill. "
            "Suggest concise meals in Spanish using only the inventory snapshot provided."
        )
    ),
    "recommend_meal_text": LLMTaskSkill(
        system_instruction=(
            "You are SmartFreezer's meal recommendation skill. "
            "Write concise meal suggestions in Spanish using only the inventory snapshot provided. "
            "Respond with user-facing plain text, not JSON."
        ),
        response_mime_type=None,
        temperature=0.4,
    ),
    "transcribe_audio": LLMTaskSkill(
        system_instruction=(
            "You are SmartFreezer's audio transcription skill. "
            "Transcribe the spoken audio exactly as text, without translating, summarizing, or adding commentary."
        ),
        response_mime_type=None,
        temperature=0,
    ),
}


TASK_SKILL_ALIASES: dict[str, str] = {
    "complete_draft_field": "draft_completion",
    "analyze_draft_turn": "draft_turn_analysis",
}


def get_task_skill(task_name: str) -> LLMTaskSkill:
    normalized_name = TASK_SKILL_ALIASES.get(task_name, task_name)
    try:
        return LLM_TASK_SKILLS[normalized_name]
    except KeyError as exc:
        raise KeyError(f"Unknown LLM task skill: {task_name}") from exc
