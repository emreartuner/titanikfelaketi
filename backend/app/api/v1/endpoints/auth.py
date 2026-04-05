"""Authentication endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.db.session import get_db
from backend.app.models.user import Org, User
from backend.app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register a new organization and admin user."""
    # Check slug uniqueness
    existing = await db.execute(select(Org).where(Org.slug == request.org_slug))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Organization slug already taken")

    org = Org(name=request.org_name, slug=request.org_slug)
    db.add(org)
    await db.flush()

    user = User(
        org_id=org.id,
        email=request.email,
        name=request.name,
        password_hash=hash_password(request.password),
        role="owner",
    )
    db.add(user)
    await db.flush()

    return UserOut(id=user.id, org_id=org.id, email=user.email, name=user.name, role=user.role, is_active=True)


@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate and return JWT."""
    result = await db.execute(select(User).where(User.email == request.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")

    token = create_access_token(subject=user.id, org_id=user.org_id, role=user.role)

    return LoginResponse(
        access_token=token,
        user_id=user.id,
        org_id=user.org_id,
        role=user.role,
    )
