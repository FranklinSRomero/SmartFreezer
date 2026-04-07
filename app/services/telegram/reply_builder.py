from app.templates import telegram_messages


class ReplyBuilder:
    def build_start(self, auth_required: bool = False) -> str:
        return telegram_messages.start_message(auth_required)

    def build_help(self) -> str:
        return telegram_messages.help_message()

    def build_unsupported(self) -> str:
        return telegram_messages.unsupported_message()

    def build_inventory_summary(self, lots: list) -> str:
        if not lots:
            return "No tienes lotes activos registrados."
        lines = [
            telegram_messages.format_quantity_phrase(lot.quantity, lot.unit, lot.item_name)
            + (f", vence {lot.expires_on.isoformat()}" if lot.expires_on else "")
            + (f", ubicación {lot.storage_location}" if getattr(lot, "storage_location", None) else "")
            for lot in lots[:10]
        ]
        return "Inventario actual:\n" + "\n".join(f"- {line}" for line in lines)

    def build_draft_summary(self, draft) -> str:
        if draft is None:
            return "No tienes borradores pendientes."
        missing = ", ".join(draft.missing_fields_json) if draft.missing_fields_json else "sin campos faltantes"
        return f"Tienes un borrador pendiente. Falta: {missing}."

    def build_upcoming_reminders(self, reminders: list) -> str:
        return telegram_messages.upcoming_reminders_message(reminders)

    def build_expiring_inventory(self, lots: list) -> str:
        return telegram_messages.upcoming_expirations_message(lots)

    def build_upcoming_expirations(self, lots: list) -> str:
        return telegram_messages.upcoming_expirations_message(lots)

    def build_auth_required(self) -> str:
        return telegram_messages.auth_required_message()

    def build_auth_success(self) -> str:
        return telegram_messages.auth_success_message()

    def build_auth_invalid(self) -> str:
        return telegram_messages.auth_invalid_message()

    def build_auth_usage(self) -> str:
        return telegram_messages.auth_usage_message()

    def build_cancel_success(self) -> str:
        return telegram_messages.cancel_success_message()

    def build_state_summary(self, draft, lots: list) -> str:
        return telegram_messages.state_message(draft, lots)
