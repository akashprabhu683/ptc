"""Authentication & session Pydantic schemas."""

import uuid
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class RegisterCompanyRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=200)
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserProfileResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    email: EmailStr
    full_name: str
    role: str
    department: Optional[str] = None
    job_title: Optional[str] = None
    is_active: bool
    permitted_mailbox_ids: List[str] = Field(default_factory=list)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    auth_provider: str = "local"
    user: UserProfileResponse
