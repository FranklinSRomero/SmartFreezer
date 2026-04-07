from collections.abc import Sequence

from app.domain.enums import ReminderKind
from app.domain.rules.quantities import has_explicit_container


def format_quantity_phrase(quantity: float, unit: str, item_name: str) -> str:
    if unit == "unidad":
        if has_explicit_container(item_name):
            return f"{quantity:g} {item_name}"
        unit_label = "unidad" if quantity == 1 else "unidades"
        return f"{quantity:g} {unit_label} de {item_name}"
    return f"{quantity:g} {unit} de {item_name}"


def registration_success(item_name: str, quantity: float, unit: str, expires_on: str | None) -> str:
    expiry_text = f" vence el {expires_on}" if expires_on else ""
    return f"Registré {format_quantity_phrase(quantity, unit, item_name)}.{expiry_text}".strip()


def draft_question(field_name: str) -> str:
    prompts = {
        "item_name": "¿Qué alimento quieres registrar? Por ejemplo: pollo, huevos o arroz.",
        "quantity": "¿Qué cantidad debo guardar? Puedes decir un número o algo como '2 huevos' o 'media docena'.",
        "unit": "¿En qué unidad está? Por ejemplo: kg, g, l o unidad.",
        "expires_on": (
            "¿Cuál es la fecha de vencimiento o consumo sugerido? "
            "Puedes decir 'mañana', '3 días' o una fecha como '3 de junio'."
        ),
        "storage_location": "¿Dónde lo vas a guardar? Por ejemplo: cajón superior, puerta o freezer grande.",
        "notes": "¿Quieres guardar una nota? Por ejemplo: abierto, marinado o porciones pequeñas.",
    }
    return prompts.get(field_name, "Necesito un dato más para completar el registro.")


def draft_clarification(field_name: str) -> str:
    prompts = {
        "item_name": "No alcancé a entender el alimento. Respóndeme solo con algo como: pollo, huevos o arroz.",
        "quantity": "No entendí la cantidad. Respóndeme algo como: 2, dos, 500 g o 2 unidades.",
        "unit": "No entendí la unidad. Respóndeme con algo como: kg, g, l o unidad.",
        "expires_on": "No entendí la fecha. Dime algo como: mañana, 3 días, 12/06 o 3 de junio.",
        "storage_location": "No entendí la ubicación. Dime algo como: puerta, cajón superior o congelador grande.",
        "notes": "No entendí la nota. Dímela de nuevo o escribe 'sin nota'.",
    }
    return prompts.get(field_name, "Necesito un poco más de detalle para completar el registro.")


def needs_more_details() -> str:
    return (
        "No entendí suficiente para registrar el alimento. "
        "Dime al menos qué es, cuánto es y cuándo vence o cuándo deberías consumirlo."
    )


def draft_confirmation(item_name: str, quantity: float, unit: str, expires_on: str | None) -> str:
    expiry_text = f", vence el {expires_on}" if expires_on else ""
    return f"Voy a guardar {format_quantity_phrase(quantity, unit, item_name)}{expiry_text}. ¿Confirmo?"


def slot_confirmation(field_name: str, value: str) -> str:
    prompts = {
        "unit": f"Entendí la unidad como {value}. ¿La dejo así?",
        "expires_on": f"Entendí la fecha como {value}. ¿La dejo así?",
        "item_name": f"Entendí el alimento como {value}. ¿Está bien?",
        "quantity": f"Entendí la cantidad como {value}. ¿Está bien?",
        "storage_location": f"Entendí la ubicación como {value}. ¿La dejo así?",
    }
    return prompts.get(field_name, f"Entendí {field_name} como {value}. ¿Está bien?")


def draft_resumed(field_name: str) -> str:
    return f"Respondo eso y seguimos con tu registro. {draft_question(field_name)}"


def correction_slot_prompt() -> str:
    return "¿Qué dato quieres corregir?"


def retry_prompt(field_name: str, retry_count: int) -> str:
    if retry_count <= 1:
        return draft_clarification(field_name)
    prompts = {
        "quantity": "Sigo sin tener clara la cantidad. Si quieres, respóndeme solo con un número: 2, 12 o 500.",
        "unit": "Sigo sin entender la unidad. Elige un botón o respóndeme solo con kg, g, l o unidad.",
        "expires_on": "Sigo sin tener clara la fecha. Usa un botón rápido o dime una fecha como 12/06.",
        "item_name": "Sigo sin tener claro el producto. Respóndeme solo con el nombre del alimento.",
        "storage_location": "Sigo sin tener clara la ubicación. Respóndeme solo con el lugar donde irá guardado.",
    }
    return prompts.get(field_name, draft_clarification(field_name))


def unsupported_message() -> str:
    return "Puedo procesar mensajes de texto y audio para registrar alimentos."


def transcription_failed() -> str:
    return "No pude procesar ese audio ahora. Intenta de nuevo o envíame el texto."


def help_message() -> str:
    return (
        "Puedo registrar alimentos, guardar borradores, mostrar inventario, "
        "decirte próximos recordatorios o vencimientos y recomendar comidas.\n"
        "Comandos: /start, /help, /auth, /agregar, /inventario, /estado, /borradores, /recordatorios, "
        "/vence, /vence_hoy, /vence_semana, /recomendar, /cancelar.\n"
        "Ejemplos: 'Guarda 2 kg de pollo que vencen mañana', "
        "'¿Qué tengo en el congelador?', '¿Qué vence pronto?' o '¿Qué me recuerdas esta semana?'."
    )


def start_message(auth_required: bool) -> str:
    intro = (
        "Soy tu asistente para registrar alimentos, consultar inventario y revisar recordatorios.\n"
        "Puedes hacer una transacción completa con un solo texto o audio.\n"
        "Comandos: /help, /auth, /agregar, /inventario, /estado, /borradores, /recordatorios, /vence, "
        "/vence_hoy, /vence_semana, /recomendar, /cancelar.\n"
        "Ejemplos: 'Guarda 2 kg de pollo que vencen mañana' o '¿Qué vence pronto?'."
    )
    if auth_required:
        return intro + "\nPrimero autoriza este chat con /auth TU_CODIGO."
    return intro


def auth_required_message() -> str:
    return (
        "Este bot está protegido. Usa /auth TU_CODIGO para autorizar este chat antes de usarlo."
    )


def auth_success_message() -> str:
    return (
        "Chat autorizado. Ya puedes usar el bot con normalidad.\n"
        "Prueba con 'Guarda 2 kg de pollo que vencen mañana' o usa /help para ver opciones."
    )


def auth_invalid_message() -> str:
    return (
        "No pude autorizar este chat. Vuelve a intentarlo con /auth TU_CODIGO.\n"
        "Ejemplo: /auth mi-codigo-secreto"
    )


def auth_usage_message() -> str:
    return "Para autorizar este chat usa /auth TU_CODIGO. Ejemplo: /auth mi-codigo-secreto"


def cancel_success_message() -> str:
    return "Cancelé el borrador actual."


def recommendation_message(lines: Sequence[str]) -> str:
    return "Sugerencias de comida:\n" + "\n".join(f"- {line}" for line in lines)


def upcoming_reminders_message(reminders: Sequence) -> str:
    if not reminders:
        return "No tienes recordatorios próximos."
    lines = []
    for reminder in reminders[:5]:
        lot = getattr(reminder, "inventory_lot", None)
        item_name = getattr(lot, "item_name", None) or reminder.payload_json.get("item_name", "alimento")
        kind = getattr(reminder, "kind", "recordatorio")
        kind_text = _reminder_kind_label(kind)
        lines.append(f"{item_name}: {kind_text} el {reminder.remind_at.date().isoformat()}")
    return "Próximos recordatorios:\n" + "\n".join(f"- {line}" for line in lines)


def _reminder_kind_label(kind: str) -> str:
    if kind == ReminderKind.EXPIRY_WARNING.value:
        return "vence pronto"
    if kind == ReminderKind.EXPIRY_DUE.value:
        return "vence"
    return "recordatorio"


def upcoming_expirations_message(lots: Sequence) -> str:
    if not lots:
        return "No tienes vencimientos próximos registrados."
    lines = [f"{lot.item_name}: vence el {lot.expires_on.isoformat()}" for lot in lots[:5] if lot.expires_on]
    if not lines:
        return "No tienes vencimientos próximos registrados."
    return "Próximos vencimientos:\n" + "\n".join(f"- {line}" for line in lines)


def state_message(draft, lots: Sequence) -> str:
    if draft is not None:
        missing = ", ".join(draft.missing_fields_json) if draft.missing_fields_json else "listo para confirmar"
        return f"Tienes un registro en curso. Falta: {missing}."
    if lots:
        return f"No tienes un borrador activo. Tienes {len(lots)} lotes activos."
    return "No tienes un borrador activo ni lotes registrados."
