from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session
from app.db.repositories.drafts import DraftRepository
from app.schemas.drafts import DraftResponse

router = APIRouter(prefix="/drafts", tags=["drafts"])


@router.get("", response_model=list[DraftResponse])
async def list_drafts(session: AsyncSession = Depends(db_session)) -> list[DraftResponse]:
    drafts = await DraftRepository(session).list_pending()
    return [DraftResponse.model_validate(draft) for draft in drafts]


@router.get("/{draft_id}", response_model=DraftResponse)
async def get_draft(draft_id: UUID, session: AsyncSession = Depends(db_session)) -> DraftResponse:
    draft = await DraftRepository(session).get_by_id(draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="draft not found")
    return DraftResponse.model_validate(draft)
