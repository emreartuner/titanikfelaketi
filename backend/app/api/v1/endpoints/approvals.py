"""Approval workflow endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, status

from backend.app.schemas.decision import (
    ApprovalOut,
    ApprovalRequestCreate,
    ApprovalResponseSubmit,
)
from backend.app.services.approval_service import ApprovalService
from backend.app.api.v1.deps import get_current_user, get_approval_service

router = APIRouter(prefix="/approval", tags=["approvals"])


@router.post("/request", response_model=ApprovalOut, status_code=status.HTTP_201_CREATED)
async def request_approval(
    request: ApprovalRequestCreate,
    service: ApprovalService = Depends(get_approval_service),
    current_user: dict = Depends(get_current_user),
):
    """Create a new approval request."""
    return await service.create_approval(
        org_id=current_user["org_id"],
        requested_by=current_user["user_id"],
        request=request,
    )


@router.get("/pending", response_model=list[ApprovalOut])
async def get_pending_approvals(
    service: ApprovalService = Depends(get_approval_service),
    current_user: dict = Depends(get_current_user),
):
    """Get all pending approvals assigned to the current user."""
    return await service.get_pending_for_user(user_id=current_user["user_id"])


@router.post("/{approval_id}/respond", response_model=ApprovalOut)
async def respond_to_approval(
    approval_id: UUID,
    response: ApprovalResponseSubmit,
    service: ApprovalService = Depends(get_approval_service),
    current_user: dict = Depends(get_current_user),
):
    """Approve or reject an approval request."""
    return await service.respond(
        approval_id=approval_id,
        user_id=current_user["user_id"],
        response=response,
    )
