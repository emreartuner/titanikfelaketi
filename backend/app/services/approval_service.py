"""Approval workflow service."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.decision import Approval, ActionPlan, DecisionSession
from backend.app.schemas.decision import ApprovalOut, ApprovalRequestCreate, ApprovalResponseSubmit


class ApprovalService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_approval(
        self, org_id: str, requested_by: str, request: ApprovalRequestCreate,
    ) -> ApprovalOut:
        approval = Approval(
            session_id=request.session_id,
            action_plan_id=request.action_plan_id,
            task_id=request.task_id,
            approval_type=request.approval_type,
            title=request.title,
            description=request.description,
            requested_by=requested_by,
            assigned_to=request.assigned_to,
            status="pending",
        )
        self.db.add(approval)
        await self.db.flush()
        return self._to_schema(approval)

    async def get_pending_for_user(self, user_id: str) -> list[ApprovalOut]:
        result = await self.db.execute(
            select(Approval)
            .where(Approval.assigned_to == user_id, Approval.status == "pending")
            .order_by(Approval.created_at.desc())
        )
        return [self._to_schema(a) for a in result.scalars().all()]

    async def respond(
        self, approval_id: UUID, user_id: str, response: ApprovalResponseSubmit,
    ) -> ApprovalOut:
        result = await self.db.execute(
            select(Approval).where(Approval.id == approval_id)
        )
        approval = result.scalar_one()

        if str(approval.assigned_to) != str(user_id):
            raise PermissionError("Only the assigned approver can respond")

        approval.status = response.status
        approval.response_note = response.response_note
        approval.responded_at = datetime.now(timezone.utc)

        # Cascade approval status
        if response.status == "approved" and approval.action_plan_id:
            plan_result = await self.db.execute(
                select(ActionPlan).where(ActionPlan.id == approval.action_plan_id)
            )
            plan = plan_result.scalar_one_or_none()
            if plan:
                plan.status = "approved"
                # Also update session
                session_result = await self.db.execute(
                    select(DecisionSession).where(DecisionSession.id == approval.session_id)
                )
                session = session_result.scalar_one_or_none()
                if session:
                    session.status = "executing"

        await self.db.flush()
        return self._to_schema(approval)

    def _to_schema(self, a: Approval) -> ApprovalOut:
        return ApprovalOut(
            id=a.id,
            approval_type=a.approval_type,
            title=a.title,
            description=a.description,
            status=a.status,
            requested_by=a.requested_by,
            assigned_to=a.assigned_to,
            decision_data=a.decision_data,
            created_at=a.created_at,
            responded_at=a.responded_at,
        )
