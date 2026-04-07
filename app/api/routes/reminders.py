from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session
from app.db.repositories.reminders import ReminderRepository
from app.schemas.reminders import ReminderResponse

router = APIRouter(prefix="/reminders", tags=["reminders"])


@router.get("", response_model=list[ReminderResponse])
async def list_reminders(session: AsyncSession = Depends(db_session)) -> list[ReminderResponse]:
    reminders = await ReminderRepository(session).list_all()
    return [ReminderResponse.model_validate(reminder) for reminder in reminders]
