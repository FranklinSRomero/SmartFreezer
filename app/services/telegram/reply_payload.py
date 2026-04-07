from dataclasses import dataclass


@dataclass(slots=True)
class TelegramReply:
    text: str
    reply_markup: dict | None = None


def confirmation_reply(text: str) -> TelegramReply:
    return TelegramReply(
        text=text,
        reply_markup={
            "keyboard": [[{"text": "Sí"}, {"text": "Corregir"}, {"text": "Cancelar"}]],
            "resize_keyboard": True,
            "one_time_keyboard": True,
            "input_field_placeholder": "Confirma o corrige",
        },
    )


def unit_reply(text: str) -> TelegramReply:
    return TelegramReply(
        text=text,
        reply_markup={
            "keyboard": [
                [{"text": "unidad"}, {"text": "kg"}],
                [{"text": "g"}, {"text": "l"}],
            ],
            "resize_keyboard": True,
            "one_time_keyboard": True,
            "input_field_placeholder": "Elige la unidad",
        },
    )


def date_reply(text: str) -> TelegramReply:
    return TelegramReply(
        text=text,
        reply_markup={
            "keyboard": [
                [{"text": "Hoy"}, {"text": "Mañana"}],
                [{"text": "3 días"}, {"text": "1 semana"}],
                [{"text": "Cancelar"}],
            ],
            "resize_keyboard": True,
            "one_time_keyboard": True,
            "input_field_placeholder": "Elige o escribe una fecha",
        },
    )


def correction_slot_reply(text: str) -> TelegramReply:
    return TelegramReply(
        text=text,
        reply_markup={
            "keyboard": [
                [{"text": "Producto"}, {"text": "Cantidad"}],
                [{"text": "Unidad"}, {"text": "Fecha"}],
                [{"text": "Ubicación"}, {"text": "Notas"}],
                [{"text": "Cancelar"}],
            ],
            "resize_keyboard": True,
            "one_time_keyboard": True,
            "input_field_placeholder": "¿Qué quieres corregir?",
        },
    )


def yes_no_cancel_reply(text: str) -> TelegramReply:
    return TelegramReply(
        text=text,
        reply_markup={
            "keyboard": [[{"text": "Sí"}, {"text": "No"}, {"text": "Cancelar"}]],
            "resize_keyboard": True,
            "one_time_keyboard": True,
            "input_field_placeholder": "Confirma o rechaza ese dato",
        },
    )


def text_reply(text: str) -> TelegramReply:
    return TelegramReply(text=text)


def clear_keyboard_reply(text: str) -> TelegramReply:
    return TelegramReply(text=text, reply_markup={"remove_keyboard": True})
