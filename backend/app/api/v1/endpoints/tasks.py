"""Task and action plan endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, status

from backend.app.schemas.decision import (
    ActionPlanOut,
    TaskCreateRequest,
    TaskOut,
)
from backend.app.services.decision_service import DecisionService
from backend.app.api.v1.deps import get_current_user, get_decision_service

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("/{session_id}/plan", response_model=ActionPlanOut)
async def get_action_plan(
    session_id: UUID,
    service: DecisionService = Depends(get_decision_service),
    current_user: dict = Depends(get_current_user),
):
    """Get the action plan for a decision session."""
    return await service.get_action_plan(session_id=session_id, org_id=current_user["org_id"])


@router.post("/create", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    request: TaskCreateRequest,
    service: DecisionService = Depends(get_decision_service),
    current_user: dict = Depends(get_current_user),
):
    """Manually create a task within an action plan."""
    return await service.create_task(
        org_id=current_user["org_id"],
        user_id=current_user["user_id"],
        request=request,
    )


@router.patch("/{task_id}/status")
async def update_task_status(
    task_id: UUID,
    new_status: str,
    service: DecisionService = Depends(get_decision_service),
    current_user: dict = Depends(get_current_user),
):
    """Update task status."""
    return await service.update_task_status(
        task_id=task_id,
        org_id=current_user["org_id"],
        new_status=new_status,
    )
