"""API v1 router combining all endpoint modules."""

from fastapi import APIRouter

from backend.app.api.v1.endpoints import auth, decisions, questions, tasks, approvals

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(decisions.router)
api_router.include_router(questions.router)
api_router.include_router(tasks.router)
api_router.include_router(approvals.router)
