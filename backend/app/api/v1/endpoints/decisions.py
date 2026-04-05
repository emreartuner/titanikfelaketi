"""Decision session endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.session import get_db
from backend.app.models.decision import DecisionSession, Question, Answer, DecisionOption, ActionPlan
from backend.app.schemas.decision import (
    DecisionStartRequest,
    DecisionStartResponse,
    AnswerSubmitRequest,
    AnswerSubmitResponse,
    DecisionOptionsResponse,
    DecisionSelectRequest,
    DecisionSelectResponse,
    SessionStatusResponse,
)
from backend.app.services.decision_service import DecisionService
from backend.app.api.v1.deps import get_current_user, get_decision_service

router = APIRouter(prefix="/decision", tags=["decisions"])


@router.post("/start", response_model=DecisionStartResponse, status_code=status.HTTP_201_CREATED)
async def start_decision(
    request: DecisionStartRequest,
    service: DecisionService = Depends(get_decision_service),
    current_user: dict = Depends(get_current_user),
):
    """Start a new decision session. AI generates initial clarifying questions."""
    return await service.start_session(
        user_id=current_user["user_id"],
        org_id=current_user["org_id"],
        request=request,
    )


@router.get("/{session_id}/status", response_model=SessionStatusResponse)
async def get_session_status(
    session_id: UUID,
    service: DecisionService = Depends(get_decision_service),
    current_user: dict = Depends(get_current_user),
):
    """Get current status and progress of a decision session."""
    return await service.get_session_status(session_id=session_id, org_id=current_user["org_id"])


@router.get("/{session_id}/options", response_model=DecisionOptionsResponse)
async def get_decision_options(
    session_id: UUID,
    service: DecisionService = Depends(get_decision_service),
    current_user: dict = Depends(get_current_user),
):
    """Get AI-generated decision options with scoring and recommendation."""
    return await service.get_or_generate_options(session_id=session_id, org_id=current_user["org_id"])


@router.post("/{session_id}/select", response_model=DecisionSelectResponse)
async def select_decision(
    session_id: UUID,
    request: DecisionSelectRequest,
    service: DecisionService = Depends(get_decision_service),
    current_user: dict = Depends(get_current_user),
):
    """Select a decision option. Generates action plan and triggers approval if needed."""
    return await service.select_option(
        session_id=session_id,
        org_id=current_user["org_id"],
        user_id=current_user["user_id"],
        request=request,
    )
