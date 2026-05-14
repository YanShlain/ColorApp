import logging

from fastapi import APIRouter, HTTPException

from app.api.schemas import HealthResponse, SubmitRequest, SubmitResponse
from app.business import votes

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(healthy=True)


@router.post("/submit", response_model=SubmitResponse)
def submit(request: SubmitRequest) -> SubmitResponse:
    logger.info(
        "POST /submit payload: chosen_color=%s",
        request.chosen_color,
    )
    try:
        result = votes.submit_vote(request.chosen_color)
    except Exception:
        logger.exception("POST /submit failed")
        raise HTTPException(status_code=500, detail="Internal server error") from None

    return SubmitResponse(**result)


@router.get("/internal/vote-totals")
def vote_totals() -> dict[str, int]:
    return votes.get_local_counts()
