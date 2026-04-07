from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.inventory_lot import InventoryLot
from app.domain.enums import InventoryLotStatus


class InventoryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, lot: InventoryLot) -> InventoryLot:
        self.session.add(lot)
        await self.session.flush()
        return lot

    async def list_active_by_user(self, user_id) -> list[InventoryLot]:
        result = await self.session.execute(
            select(InventoryLot)
            .where(
                InventoryLot.user_id == user_id,
                InventoryLot.status == InventoryLotStatus.ACTIVE.value,
            )
            .order_by(InventoryLot.expires_on.asc().nullslast(), InventoryLot.created_at.desc())
        )
        return list(result.scalars().all())

    async def list_all(self) -> list[InventoryLot]:
        result = await self.session.execute(
            select(InventoryLot).order_by(
                InventoryLot.expires_on.asc().nullslast(), InventoryLot.created_at.desc()
            )
        )
        return list(result.scalars().all())

    async def get_by_id(self, lot_id) -> InventoryLot | None:
        result = await self.session.execute(select(InventoryLot).where(InventoryLot.id == lot_id))
        return result.scalar_one_or_none()
