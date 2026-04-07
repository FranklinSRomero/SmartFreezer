from app.db.models.inventory_lot import InventoryLot
from app.db.repositories.inventory import InventoryRepository
from app.db.repositories.reminders import ReminderRepository
from app.services.reminders.reminder_service import ReminderService


class InventoryService:
    def __init__(self, inventory: InventoryRepository, reminders: ReminderRepository) -> None:
        self.inventory = inventory
        self.reminder_service = ReminderService(reminders)

    async def create_lot(self, user_id, payload: dict, timezone_name: str) -> InventoryLot:
        lot = InventoryLot(user_id=user_id, **payload)
        lot = await self.inventory.create(lot)
        await self.reminder_service.create_for_lot(user_id, lot, timezone_name)
        return lot
