from datetime import UTC, datetime

from app.domain.enums import ReminderStatus
from app.services.telegram.bot_client import TelegramBotClient


class ReminderDispatcher:
    def __init__(self) -> None:
        self.bot = TelegramBotClient()

    async def dispatch(self, reminder, chat_id: int) -> None:
        item_name = reminder.payload_json.get("item_name", "tu alimento")
        await self.bot.send_message(chat_id, f"Recordatorio: revisa {item_name}.")
        reminder.status = ReminderStatus.SENT.value
        reminder.sent_at = datetime.now(UTC)
