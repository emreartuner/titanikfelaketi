"""Authentication schemas."""

from uuid import UUID
from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    email: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: UUID
    org_id: UUID
    role: str

class RegisterRequest(BaseModel):
    org_name: str
    org_slug: str
    email: str
    name: str
    password: str

class UserOut(BaseModel):
    id: UUID
    org_id: UUID
    email: str
    name: str
    role: str
    is_active: bool
