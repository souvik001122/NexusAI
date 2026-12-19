from pydantic import BaseModel, Field

from app.schemas.search import Citation


class ResearchRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    top_k: int | None = Field(default=None, ge=1, le=20)


class ResearchResponse(BaseModel):
    answer: str
    citations: list[Citation]
