from pydantic import BaseModel


class RecommendationPreviewRequest(BaseModel):
    telegram_user_id: int


class RecommendationPreviewResponse(BaseModel):
    text: str
