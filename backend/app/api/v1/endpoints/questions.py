"""Question and answer endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, status

from backend.app.schemas.decision import (
    AnswerSubmitRequest,
    AnswerSubmitResponse,
    QuestionOut,
)
from backend.app.services.decision_service import DecisionService
from backend.app.api.v1.deps import get_current_user, get_decision_service

router = APIRouter(prefix="/questions", tags=["questions"])


@router.get("/{session_id}", response_model=list[QuestionOut])
async def get_questions(
    session_id: UUID,
    service: DecisionService = Depends(get_decision_service),
    current_user: dict = Depends(get_current_user),
):
    """Get all pending questions for a decision session."""
    return await service.get_pending_questions(session_id=session_id, org_id=current_user["org_id"])


@router.post("/{session_id}/generate", response_model=list[QuestionOut])
async def generate_questions(
    session_id: UUID,
    service: DecisionService = Depends(get_decision_service),
    current_user: dict = Depends(get_current_user),
):
    """Force AI to generate additional questions based on current context."""
    return await service.generate_follow_up_questions(session_id=session_id, org_id=current_user["org_id"])


@router.post("/{session_id}/submit", response_model=AnswerSubmitResponse)
async def submit_answers(
    session_id: UUID,
    request: AnswerSubmitRequest,
    service: DecisionService = Depends(get_decision_service),
    current_user: dict = Depends(get_current_user),
):
    """Submit answers. Validates, stores, and determines next step (more questions or decision generation)."""
    return await service.submit_answers(
        session_id=session_id,
        org_id=current_user["org_id"],
        user_id=current_user["user_id"],
        request=request,
    )
