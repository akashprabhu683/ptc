"""FastAPI authentication, tenant isolation, and Role-Based Access Control (RBAC) dependencies."""

import uuid
from dataclasses import dataclass
from typing import List, Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models import Company, Employee

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    employee: Employee
    company: Company
    role: str
    company_id: uuid.UUID
    employee_id: uuid.UUID
    permitted_mailbox_ids: List[str]


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    employee: Optional[Employee] = None
    # Match either employee.id or employee.profile_id (for Supabase Auth JWTs)
    try:
        sub_uuid = uuid.UUID(str(sub))
        employee = (
            db.query(Employee)
            .filter((Employee.id == sub_uuid) | (Employee.profile_id == sub_uuid))
            .first()
        )
    except ValueError:
        employee = None

    if not employee or not employee.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account inactive or not found")

    company = db.query(Company).filter(Company.id == employee.company_id).first()
    if not company:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Company tenant not found")

    permitted = [str(m) for m in (employee.permitted_mailbox_ids or [])]
    return AuthContext(
        employee=employee,
        company=company,
        role=employee.role,
        company_id=company.id,
        employee_id=employee.id,
        permitted_mailbox_ids=permitted,
    )


def require_roles(*allowed_roles: str):
    """Dependency factory enforcing backend RBAC."""
    def _checker(ctx: AuthContext = Depends(get_current_user)) -> AuthContext:
        if ctx.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ctx.role}' is not authorized for this action",
            )
        return ctx
    return _checker


require_admin = require_roles("owner", "admin")
require_manager_or_admin = require_roles("owner", "admin", "manager")
