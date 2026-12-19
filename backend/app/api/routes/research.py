from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.research import ResearchRequest, ResearchResponse
from app.services.llm import LLMProviderError
from app.services.research_graph import ResearchGraph

router = APIRouter(prefix="/research", tags=["research"])


@router.post("/chat", response_model=ResearchResponse)
def research_chat(
    request: ResearchRequest,
    db: Session = Depends(get_db),
) -> ResearchResponse:
    try:
        return ResearchGraph(db).invoke(request.message, request.top_k)
    except LLMProviderError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=502,
            detail=str(error),
        ) from error
