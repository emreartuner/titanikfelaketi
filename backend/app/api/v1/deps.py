"""Shared API dependencies."""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import decode_access_token
from backend.app.db.session import get_db
from backend.app.services.ai.claude_service import ClaudeService
from backend.app.services.decision_service import DecisionService
from backend.app.services.approval_service import ApprovalService

security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:
    try:
        payload = decode_access_token(credentials.credentials)
        return {
            "user_id": payload["sub"],
            "org_id": payload["org_id"],
            "role": payload["role"],
        }
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )


def get_claude_service() -> ClaudeService:
    return ClaudeService()


async def get_decision_service(
    db: AsyncSession = Depends(get_db),
    claude: ClaudeService = Depends(get_claude_service),
) -> DecisionService:
    return DecisionService(db=db, claude=claude)


async def get_approval_service(
    db: AsyncSession = Depends(get_db),
) -> ApprovalService:
    return ApprovalService(db=db)
