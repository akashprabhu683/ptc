"""Real-time database-backed analytics endpoints (no hardcoded mock metrics)."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.helpers import apply_email_rbac_filter
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user
from app.models import ActivityLog, Email, Employee
from app.models.base import ensure_utc
from app.schemas.automation import (
    AnalyticsOverviewResponse,
    CategoryDemandPoint,
    EmailVolumePoint,
    EmployeePerformancePoint,
    ResponsePerformanceResponse,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def get_analytics_overview(
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    base_q = apply_email_rbac_filter(db.query(Email), ctx)

    total_emails = base_q.filter(Email.direction == "inbound").count()
    new_emails = base_q.filter(Email.direction == "inbound", Email.status == "new").count()
    unread_emails = base_q.filter(Email.direction == "inbound", Email.is_read.is_(False), Email.is_spam.is_(False)).count()
    ai_classified_emails = base_q.filter(Email.direction == "inbound", Email.ai_status == "completed").count()
    pending_replies = base_q.filter(
        Email.direction == "inbound",
        Email.status.in_(["new", "pending_reply"]),
        Email.is_spam.is_(False),
        Email.is_archived.is_(False),
    ).count()
    acknowledgements_sent = base_q.filter(Email.direction == "inbound", Email.ack_status == "sent").count()
    urgent_emails = base_q.filter(
        Email.direction == "inbound",
        Email.priority == "Urgent",
        Email.status != "resolved",
        Email.is_spam.is_(False),
    ).count()
    resolved_enquiries = base_q.filter(Email.direction == "inbound", Email.status == "resolved").count()

    logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.company_id == ctx.company_id)
        .order_by(ActivityLog.created_at.desc())
        .limit(15)
        .all()
    )
    recent_activity = [
        {
            "id": str(l.id),
            "event_type": l.event_type,
            "level": l.level,
            "message": l.message,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]

    return AnalyticsOverviewResponse(
        total_emails=total_emails,
        new_emails=new_emails,
        unread_emails=unread_emails,
        ai_classified_emails=ai_classified_emails,
        pending_replies=pending_replies,
        acknowledgements_sent=acknowledgements_sent,
        urgent_emails=urgent_emails,
        resolved_enquiries=resolved_enquiries,
        recent_activity=recent_activity,
    )


@router.get("/email-volume", response_model=List[EmailVolumePoint])
def get_email_volume(
    granularity: str = Query(default="day", pattern="^(day|week|month)$"),
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    lookback_days = {"day": 14, "week": 84, "month": 180}[granularity]
    since = now - timedelta(days=lookback_days)

    emails = (
        apply_email_rbac_filter(db.query(Email), ctx)
        .filter(Email.received_at >= since)
        .order_by(Email.received_at.asc())
        .all()
    )

    buckets = defaultdict(lambda: {"incoming": 0, "outgoing": 0})
    for e in emails:
        dt = e.received_at
        if granularity == "day":
            key = dt.strftime("%Y-%m-%d")
        elif granularity == "week":
            iso = dt.isocalendar()
            key = f"{iso.year}-W{iso.week:02d}"
        else:
            key = dt.strftime("%Y-%m")

        if e.direction == "outbound":
            buckets[key]["outgoing"] += 1
        else:
            buckets[key]["incoming"] += 1

    return [
        EmailVolumePoint(period=k, incoming=v["incoming"], outgoing=v["outgoing"])
        for k, v in sorted(buckets.items())
    ]


@router.get("/product-demand", response_model=List[CategoryDemandPoint])
def get_product_demand(
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    emails = (
        apply_email_rbac_filter(db.query(Email), ctx)
        .filter(Email.direction == "inbound", Email.is_spam.is_(False))
        .all()
    )
    counts = defaultdict(int)
    for e in emails:
        counts[e.product_category or "Unclassified"] += 1
    return [
        CategoryDemandPoint(category=cat, count=cnt)
        for cat, cnt in sorted(counts.items(), key=lambda x: x[1], reverse=True)
    ]


@router.get("/email-purpose", response_model=List[CategoryDemandPoint])
def get_email_purpose_breakdown(
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    emails = (
        apply_email_rbac_filter(db.query(Email), ctx)
        .filter(Email.direction == "inbound")
        .all()
    )
    counts = defaultdict(int)
    for e in emails:
        counts[e.email_purpose or "Unclassified"] += 1
    return [
        CategoryDemandPoint(category=cat, count=cnt)
        for cat, cnt in sorted(counts.items(), key=lambda x: x[1], reverse=True)
    ]


@router.get("/response-performance", response_model=ResponsePerformanceResponse)
def get_response_performance(
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inbound = (
        apply_email_rbac_filter(db.query(Email), ctx)
        .filter(Email.direction == "inbound", Email.is_spam.is_(False))
        .all()
    )
    all_diffs = []
    for e in inbound:
        if e.first_replied_at and e.received_at:
            mins = (ensure_utc(e.first_replied_at) - ensure_utc(e.received_at)).total_seconds() / 60.0
            if mins >= 0:
                all_diffs.append(mins)

    avg_mins = round(sum(all_diffs) / len(all_diffs), 1) if all_diffs else None
    pending_count = sum(1 for e in inbound if e.status in {"new", "pending_reply"})
    resolved_count = sum(1 for e in inbound if e.status == "resolved")

    employees = db.query(Employee).filter(Employee.company_id == ctx.company_id, Employee.is_active.is_(True)).all()
    emp_points: List[EmployeePerformancePoint] = []
    for emp in employees:
        emp_emails = [e for e in inbound if e.assigned_employee_id == emp.id]
        emp_diffs = [
            (ensure_utc(e.first_replied_at) - ensure_utc(e.received_at)).total_seconds() / 60.0
            for e in emp_emails
            if e.first_replied_at and e.received_at and (ensure_utc(e.first_replied_at) - ensure_utc(e.received_at)).total_seconds() >= 0
        ]
        emp_points.append(
            EmployeePerformancePoint(
                employee_id=emp.id,
                employee_name=emp.full_name,
                assigned_count=len(emp_emails),
                pending_count=sum(1 for e in emp_emails if e.status in {"new", "pending_reply"}),
                resolved_count=sum(1 for e in emp_emails if e.status == "resolved"),
                avg_response_minutes=round(sum(emp_diffs) / len(emp_diffs), 1) if emp_diffs else None,
            )
        )

    return ResponsePerformanceResponse(
        avg_response_minutes=avg_mins,
        pending_enquiries=pending_count,
        resolved_enquiries=resolved_count,
        employees=emp_points,
    )
