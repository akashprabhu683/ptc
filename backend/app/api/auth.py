"""Authentication endpoints: login, company onboarding registration, logout, and current user."""

import re
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user
from app.core.rate_limit import limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.models import ActivityLog, Company, Employee, Profile
from app.schemas.auth import LoginRequest, RegisterCompanyRequest, TokenResponse, UserProfileResponse
from app.services.seed_company import seed_company_defaults

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_user_profile(employee: Employee, company: Company) -> UserProfileResponse:
    return UserProfileResponse(
        id=employee.id,
        company_id=company.id,
        company_name=company.name,
        email=employee.email,
        full_name=employee.full_name,
        role=employee.role,
        department=employee.department,
        job_title=employee.job_title,
        is_active=employee.is_active,
        permitted_mailbox_ids=[str(m) for m in (employee.permitted_mailbox_ids or [])],
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("15/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    employee = db.query(Employee).filter(Employee.email == email_norm).first()

    # If Supabase Auth is configured, try Supabase password grant when local hash isn't matched
    if settings.is_supabase_configured and (not employee or not employee.password_hash):
        try:
            url = f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/token?grant_type=password"
            headers = {"apikey": settings.SUPABASE_ANON_KEY, "Content-Type": "application/json"}
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(url, json={"email": email_norm, "password": payload.password}, headers=headers)
            if resp.status_code == 200:
                sb_data = resp.json()
                sb_user_id = uuid.UUID(sb_data["user"]["id"])
                employee = db.query(Employee).filter(Employee.profile_id == sb_user_id).first()
                if employee and employee.is_active:
                    company = db.query(Company).filter(Company.id == employee.company_id).first()
                    if company:
                        return TokenResponse(
                            access_token=sb_data["access_token"],
                            auth_provider="supabase",
                            user=_to_user_profile(employee, company),
                        )
        except Exception:
            pass

    if not employee or not verify_password(payload.password, employee.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if not employee.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")

    company = db.query(Company).filter(Company.id == employee.company_id).first()
    if not company:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Company account not found")

    if employee.profile_id:
        profile = db.query(Profile).filter(Profile.id == employee.profile_id).first()
        if profile:
            profile.last_login_at = datetime.now(timezone.utc)

    db.add(
        ActivityLog(
            company_id=company.id,
            actor_employee_id=employee.id,
            event_type="user_login",
            level="info",
            message=f"{employee.full_name} ({employee.role}) signed in",
        )
    )
    db.commit()

    token = create_access_token(
        subject=str(employee.id),
        claims={"company_id": str(company.id), "role": employee.role, "email": employee.email},
    )
    return TokenResponse(access_token=token, auth_provider="local", user=_to_user_profile(employee, company))


@router.post("/register-company", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def register_company(request: Request, payload: RegisterCompanyRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    existing_emp = db.query(Employee).filter(Employee.email == email_norm).first()
    if existing_emp:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    base_slug = re.sub(r"[^a-z0-9]+", "-", payload.company_name.lower()).strip("-") or "company"
    slug = f"{base_slug}-{uuid.uuid4().hex[:6]}"

    company = Company(
        name=payload.company_name.strip(),
        slug=slug,
        contact_email=email_norm,
        ack_sender_display_name=payload.company_name.strip(),
        default_signature=f"Best regards,\n{payload.company_name.strip()}",
    )
    db.add(company)
    db.flush()

    profile = Profile(
        id=uuid.uuid4(),
        company_id=company.id,
        email=email_norm,
        full_name=payload.full_name.strip(),
        role="owner",
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(profile)
    db.flush()

    owner = Employee(
        company_id=company.id,
        profile_id=profile.id,
        full_name=payload.full_name.strip(),
        email=email_norm,
        role="owner",
        job_title="Company Owner",
        is_active=True,
        password_hash=hash_password(payload.password),
    )
    db.add(owner)
    seed_company_defaults(db, company)
    db.commit()
    db.refresh(owner)

    token = create_access_token(
        subject=str(owner.id),
        claims={"company_id": str(company.id), "role": owner.role, "email": owner.email},
    )
    return TokenResponse(access_token=token, auth_provider="local", user=_to_user_profile(owner, company))


@router.post("/logout")
def logout(ctx: AuthContext = Depends(get_current_user), db: Session = Depends(get_db)):
    db.add(
        ActivityLog(
            company_id=ctx.company_id,
            actor_employee_id=ctx.employee_id,
            event_type="user_logout",
            level="info",
            message=f"{ctx.employee.full_name} signed out",
        )
    )
    db.commit()
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserProfileResponse)
def get_me(ctx: AuthContext = Depends(get_current_user)):
    return _to_user_profile(ctx.employee, ctx.company)
