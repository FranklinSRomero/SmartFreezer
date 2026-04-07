from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session
from app.db.repositories.inventory import InventoryRepository
from app.schemas.inventory import InventoryLotResponse

router = APIRouter(prefix="/inventory/lots", tags=["inventory"])


@router.get("", response_model=list[InventoryLotResponse])
async def list_inventory(session: AsyncSession = Depends(db_session)) -> list[InventoryLotResponse]:
    lots = await InventoryRepository(session).list_all()
    return [InventoryLotResponse.model_validate(lot) for lot in lots]


@router.get("/{lot_id}", response_model=InventoryLotResponse)
async def get_inventory_lot(lot_id: UUID, session: AsyncSession = Depends(db_session)) -> InventoryLotResponse:
    lot = await InventoryRepository(session).get_by_id(lot_id)
    if lot is None:
        raise HTTPException(status_code=404, detail="lot not found")
    return InventoryLotResponse.model_validate(lot)
