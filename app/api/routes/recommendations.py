from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import db_session
from app.db.repositories.inventory import InventoryRepository
from app.db.repositories.recommendations import RecommendationRepository
from app.db.repositories.users import UserRepository
from app.schemas.recommendations import RecommendationPreviewRequest, RecommendationPreviewResponse
from app.services.recommendations.recommendation_service import RecommendationService

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post("/preview", response_model=RecommendationPreviewResponse)
async def preview_recommendation(
    payload: RecommendationPreviewRequest, session: AsyncSession = Depends(db_session)
) -> RecommendationPreviewResponse:
    user = await UserRepository(session).get_by_telegram_user_id(payload.telegram_user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    text = await RecommendationService(
        InventoryRepository(session), RecommendationRepository(session)
    ).generate_for_user(user)
    await session.commit()
    return RecommendationPreviewResponse(text=text)
