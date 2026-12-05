"""
routers/subscription.py - Plans, subscription purchase (UPI + reference) and platform-admin review.

Flow: hostel admin picks a plan -> pays the platform UPI ID -> submits the UPI reference ->
platform admin (emails in PLATFORM_ADMIN_EMAILS) approves -> plan becomes active until expiry.
"""

from datetime import datetime, timedelta
from io import BytesIO
import os
from typing import Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import models
from app.auth import get_current_hostel
from app.database import get_db
from app.plans import BILLING_PERIODS, PAID_PLANS, PLANS, alerts_used, effective_plan, price_for

router = APIRouter()
platform_router = APIRouter()

DAYS_PER_MONTH = 30


def platform_upi_id() -> str:
    return os.getenv("PLATFORM_UPI_ID", "").strip()


def platform_admin_emails() -> set[str]:
    return {e.strip().lower() for e in os.getenv("PLATFORM_ADMIN_EMAILS", "").split(",") if e.strip()}


def is_platform_admin(hostel: models.Hostel) -> bool:
    return (hostel.email or "").lower() in platform_admin_emails()


def require_platform_admin(hostel: models.Hostel = Depends(get_current_hostel)) -> models.Hostel:
    if not is_platform_admin(hostel):
        raise HTTPException(status_code=403, detail="Platform admin access only")
    return hostel


class SubscriptionPurchase(BaseModel):
    plan: str
    months: int
    reference: str = Field(min_length=6, max_length=100)


class PlanOverride(BaseModel):
    plan: str
    days: int = Field(default=365, ge=1, le=3650)


class SubscriptionReview(BaseModel):
    status: str
    reason: Optional[str] = Field(default=None, max_length=255)


def _usage(db: Session, hostel_id: int) -> dict:
    rooms = db.query(models.Room).filter(models.Room.hostel_id == hostel_id).count()
    tenants = db.query(models.Tenant).filter(
        models.Tenant.hostel_id == hostel_id,
        models.Tenant.status == models.TenantStatus.active,
    ).count()
    return {"rooms": rooms, "tenants": tenants}


def _payment_row(row: models.SubscriptionPayment) -> dict:
    return {
        "sub_payment_id": row.sub_payment_id, "hostel_id": row.hostel_id,
        "hostel_name": row.hostel.name if row.hostel else "", "hostel_email": row.hostel.email if row.hostel else "",
        "plan": row.plan, "plan_name": PLANS.get(row.plan, {}).get("name", row.plan),
        "months": row.months, "amount": row.amount, "reference": row.reference,
        "status": row.status, "reject_reason": row.reject_reason,
        "created_at": row.created_at, "reviewed_at": row.reviewed_at,
    }


def _upi_url(plan: str, months: int, hostel: models.Hostel) -> Optional[str]:
    upi = platform_upi_id()
    if not upi:
        return None
    return "upi://pay?" + urlencode({
        "pa": upi, "pn": os.getenv("PLATFORM_NAME", "Smart Stay")[:50],
        "am": f"{price_for(plan, months):.2f}", "cu": "INR",
        "tn": f"Smart Stay {PLANS[plan]['name']} {months}m - hostel {hostel.hostel_id}"[:80],
    })


@router.get("/")
def my_subscription(db: Session = Depends(get_db), hostel: models.Hostel = Depends(get_current_hostel)):
    current = effective_plan(hostel)
    history = db.query(models.SubscriptionPayment).filter(
        models.SubscriptionPayment.hostel_id == hostel.hostel_id
    ).order_by(models.SubscriptionPayment.sub_payment_id.desc()).limit(20).all()
    return {
        "plan": current,
        "plan_name": PLANS[current]["name"],
        "expires_at": hostel.plan_expires_at if current != "free" else None,
        "limits": {"rooms": PLANS[current]["max_rooms"], "tenants": PLANS[current]["max_tenants"],
                   "alerts_per_month": PLANS[current]["alerts_per_month"]},
        "features": PLANS[current]["features"],
        "usage": {**_usage(db, hostel.hostel_id),
                  "alerts_this_month": alerts_used(db, hostel.hostel_id, datetime.utcnow().strftime("%Y-%m"))},
        "plans": [{"key": key, **plan} for key, plan in PLANS.items()],
        "billing_periods": [{"months": m, "discount_percent": d} for m, d in BILLING_PERIODS.items()],
        "upi_configured": bool(platform_upi_id()),
        "history": [_payment_row(row) for row in history],
        "is_platform_admin": is_platform_admin(hostel),
    }


@router.get("/quote")
def quote(plan: str, months: int, hostel: models.Hostel = Depends(get_current_hostel)):
    amount = price_for(plan, months)
    upi_url = _upi_url(plan, months, hostel)
    return {
        "plan": plan, "months": months, "amount": amount, "upi_url": upi_url,
        "qr_image_url": f"/api/subscription/qr?plan={plan}&months={months}" if upi_url else None,
    }


@router.get("/qr")
def quote_qr(plan: str, months: int, hostel: models.Hostel = Depends(get_current_hostel)):
    upi_url = _upi_url(plan, months, hostel)
    if not upi_url:
        raise HTTPException(status_code=409, detail="Subscription payments are not configured yet")
    import qrcode
    output = BytesIO()
    qrcode.make(upi_url).save(output, format="PNG")
    return Response(output.getvalue(), media_type="image/png", headers={"Cache-Control": "private, max-age=300"})


@router.post("/payments", status_code=201)
def submit_subscription_payment(
    payload: SubscriptionPurchase, db: Session = Depends(get_db),
    hostel: models.Hostel = Depends(get_current_hostel),
):
    amount = price_for(payload.plan, payload.months)
    reference = payload.reference.strip()
    duplicate = db.query(models.SubscriptionPayment).filter(
        models.SubscriptionPayment.reference == reference,
        models.SubscriptionPayment.status != "REJECTED",
    ).first()
    if duplicate:
        raise HTTPException(status_code=409, detail="This UPI reference was already submitted")
    pending = db.query(models.SubscriptionPayment).filter(
        models.SubscriptionPayment.hostel_id == hostel.hostel_id,
        models.SubscriptionPayment.status == "PENDING",
    ).first()
    if pending:
        raise HTTPException(status_code=409, detail="You already have a payment waiting for approval")
    row = models.SubscriptionPayment(
        hostel_id=hostel.hostel_id, plan=payload.plan, months=payload.months,
        amount=amount, reference=reference, status="PENDING",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _payment_row(row)


# ── Platform admin (you, the SaaS owner) ─────────────────────────────

@platform_router.get("/subscription-payments")
def list_subscription_payments(
    status: Optional[str] = Query(None), db: Session = Depends(get_db),
    _: models.Hostel = Depends(require_platform_admin),
):
    query = db.query(models.SubscriptionPayment)
    if status:
        query = query.filter(models.SubscriptionPayment.status == status.upper())
    return [_payment_row(r) for r in query.order_by(models.SubscriptionPayment.sub_payment_id.desc()).limit(300).all()]


@platform_router.patch("/subscription-payments/{sub_payment_id}")
def review_subscription_payment(
    sub_payment_id: int, payload: SubscriptionReview, db: Session = Depends(get_db),
    _: models.Hostel = Depends(require_platform_admin),
):
    row = db.query(models.SubscriptionPayment).filter(
        models.SubscriptionPayment.sub_payment_id == sub_payment_id
    ).with_for_update().first()
    if not row:
        raise HTTPException(status_code=404, detail="Subscription payment not found")
    if row.status != "PENDING":
        raise HTTPException(status_code=409, detail=f"Already {row.status.lower()}")
    status = payload.status.upper()
    now = datetime.utcnow()
    if status == "APPROVED":
        hostel = row.hostel
        # Renewing the same active plan extends it; switching plans starts today.
        same_active = effective_plan(hostel, now) == row.plan and hostel.plan_expires_at
        start = hostel.plan_expires_at if same_active else now
        hostel.subscription_plan = row.plan
        hostel.plan_expires_at = start + timedelta(days=DAYS_PER_MONTH * row.months)
    elif status == "REJECTED":
        row.reject_reason = payload.reason or "Payment could not be verified"
    else:
        raise HTTPException(status_code=422, detail="Status must be APPROVED or REJECTED")
    row.status = status
    row.reviewed_at = now
    db.commit()
    db.refresh(row)
    return _payment_row(row)


@platform_router.get("/hostels")
def list_hostels(db: Session = Depends(get_db), _: models.Hostel = Depends(require_platform_admin)):
    rows = db.query(models.Hostel).order_by(models.Hostel.hostel_id.desc()).limit(500).all()
    return [{
        "hostel_id": h.hostel_id, "name": h.name, "owner_name": h.owner_name, "email": h.email,
        "plan": effective_plan(h), "expires_at": h.plan_expires_at, "created_at": h.created_at,
        **_usage(db, h.hostel_id),
    } for h in rows]


@platform_router.patch("/hostels/{hostel_id}/plan")
def set_hostel_plan(
    hostel_id: int, payload: PlanOverride, db: Session = Depends(get_db),
    _: models.Hostel = Depends(require_platform_admin),
):
    """Set a hostel's plan directly (testing, complimentary or offline-paid accounts)."""
    if payload.plan not in PLANS:
        raise HTTPException(status_code=422, detail="Unknown plan")
    hostel = db.get(models.Hostel, hostel_id)
    if not hostel:
        raise HTTPException(status_code=404, detail="Hostel not found")
    hostel.subscription_plan = payload.plan
    hostel.plan_expires_at = None if payload.plan == "free" else datetime.utcnow() + timedelta(days=payload.days)
    db.commit()
    return {"hostel_id": hostel_id, "plan": effective_plan(hostel), "expires_at": hostel.plan_expires_at}
