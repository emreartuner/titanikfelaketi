"""Audit logging service. Records all actions with before/after state."""

import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.decision import AuditLog

logger = logging.getLogger(__name__)


class AuditService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def log(
        self,
        org_id: UUID,
        action: str,
        entity_type: str,
        entity_id: UUID | None = None,
        session_id: UUID | None = None,
        user_id: UUID | None = None,
        before_state: dict | None = None,
        after_state: dict | None = None,
        ai_request: dict | None = None,
        ai_response: dict | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            org_id=org_id,
            session_id=session_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before_state=before_state,
            after_state=after_state,
            ai_request=ai_request,
            ai_response=ai_response,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.db.add(entry)
        await self.db.flush()

        logger.info(
            f"AUDIT: {action} on {entity_type}:{entity_id} by user:{user_id} in org:{org_id}"
        )
        return entry

    async def get_session_audit_trail(self, session_id: UUID) -> list[dict]:
        from sqlalchemy import select
        result = await self.db.execute(
            select(AuditLog)
            .where(AuditLog.session_id == session_id)
            .order_by(AuditLog.created_at)
        )
        logs = result.scalars().all()
        return [
            {
                "id": str(log.id),
                "action": log.action,
                "entity_type": log.entity_type,
                "entity_id": str(log.entity_id) if log.entity_id else None,
                "user_id": str(log.user_id) if log.user_id else None,
                "before_state": log.before_state,
                "after_state": log.after_state,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ]
