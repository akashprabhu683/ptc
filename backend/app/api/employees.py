"""Employee management and workload monitoring endpoints."""

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user, require_admin, require_manager_or_admin
from app.core.security import hash_password
from app.models import ActivityLog, Email, Employee, Profile
from app.models.base import ensure_utc
from app.schemas.company import EmployeeCreate, EmployeeResponse, EmployeeUpdate

router = APIRouter(prefix="/employees", tags=["Employees"])


def _calc_employee_stats(db: Session, company_id: uuid.UUID, emp: Employee) -> EmployeeResponse:
    assigned_emails = (
        db.query(Email)
        .filter(
            Email.company_id == company_id,
            Email.assigned_employee_id == emp.id,
            Email.is_deleted.is_(False),
            Email.direction == "inbound",
        )
        .all()
    )
    assigned_count = len(assigned_emails)
    pending_count = sum(1 for e in assigned_emails if e.status in {"new", "pending_reply"})
    resolved_count = sum(1 for e in assigned_emails if e.status == "resolved")
    urgent_count = sum(1 for e in assigned_emails if e.priority == "Urgent" and e.status != "resolved")

    response_mins = []
    for e in assigned_emails:
        if e.first_replied_at and e.received_at:
            diff = (ensure_utc(e.first_replied_at) - ensure_utc(e.received_at)).total_seconds() / 60.0
            if diff >= 0:
                response_mins.append(diff)
    avg_resp: Optional[float] = round(sum(response_mins) / len(response_mins), 1) if response_mins else None

    return EmployeeResponse(
        id=emp.id,
        company_id=emp.company_id,
        full_name=emp.full_name,
        email=emp.email,
        role=emp.role,
        department=emp.department,
        phone=emp.phone,
        job_title=emp.job_title,
        is_active=emp.is_active,
        max_active_enquiries=emp.max_active_enquiries,
        permitted_mailbox_ids=[str(m) for m in (emp.permitted_mailbox_ids or [])],
        assigned_count=assigned_count,
        pending_count=pending_count,
        resolved_count=resolved_count,
        urgent_count=urgent_count,
        avg_response_minutes=avg_resp,
        created_at=emp.created_at,
    )


@router.get("", response_model=List[EmployeeResponse])
def list_employees(
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Employee).filter(Employee.company_id == ctx.company_id)
    if ctx.role == "employee":
        # Employees only see basic active directory or their own stats
        query = query.filter(Employee.is_active.is_(True))
    employees = query.order_by(Employee.role.asc(), Employee.full_name.asc()).all()
    return [_calc_employee_stats(db, ctx.company_id, e) for e in employees]


@router.get("/my-dashboard", response_model=EmployeeResponse)
def get_my_employee_dashboard(
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _calc_employee_stats(db, ctx.company_id, ctx.employee)


@router.post("", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    email_norm = payload.email.strip().lower()
    existing = (
        db.query(Employee)
        .filter(Employee.company_id == ctx.company_id, Employee.email == email_norm)
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Employee email already exists in company")

    profile = Profile(
        id=uuid.uuid4(),
        company_id=ctx.company_id,
        email=email_norm,
        full_name=payload.full_name.strip(),
        role=payload.role,
        is_active=True,
    )
    db.add(profile)
    db.flush()

    emp = Employee(
        company_id=ctx.company_id,
        profile_id=profile.id,
        full_name=payload.full_name.strip(),
        email=email_norm,
        role=payload.role,
        department=payload.department,
        phone=payload.phone,
        job_title=payload.job_title,
        is_active=True,
        permitted_mailbox_ids=payload.permitted_mailbox_ids,
        password_hash=hash_password(payload.password),
    )
    db.add(emp)
    db.add(
        ActivityLog(
            company_id=ctx.company_id,
            actor_employee_id=ctx.employee_id,
            event_type="employee_created",
            level="info",
            message=f"Added employee {emp.full_name} ({emp.role})",
        )
    )
    db.commit()
    db.refresh(emp)
    return _calc_employee_stats(db, ctx.company_id, emp)


@router.patch("/{employee_id}", response_model=EmployeeResponse)
def update_employee(
    employee_id: uuid.UUID,
    payload: EmployeeUpdate,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    emp = (
        db.query(Employee)
        .filter(Employee.id == employee_id, Employee.company_id == ctx.company_id)
        .first()
    )
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

    data = payload.model_dump(exclude_unset=True)
    new_password = data.pop("password", None)
    for k, v in data.items():
        setattr(emp, k, v)
    if new_password:
        emp.password_hash = hash_password(new_password)

    if emp.profile_id:
        profile = db.query(Profile).filter(Profile.id == emp.profile_id).first()
        if profile:
            if "full_name" in data:
                profile.full_name = emp.full_name
            if "role" in data:
                profile.role = emp.role
            if "is_active" in data:
                profile.is_active = emp.is_active

    db.commit()
    db.refresh(emp)
    return _calc_employee_stats(db, ctx.company_id, emp)
