"""
plans.py - Subscription plans: the single place that defines prices, limits and features.

Change prices or limits here only; the API (/api/subscription/plans) and the UI read from it.
A hostel whose paid plan has expired is treated as "free" until it renews.
"""

from datetime import datetime
from typing import Optional

from fastapi import Depends, HTTPException

from app import models
from app.auth import get_current_hostel

# Features that can be locked behind a paid plan.
FEATURE_PAYMENTS = "payments"                # bills, UPI QR, manual UTR entry, receipts, charges
FEATURE_ONLINE_PAYMENTS = "online_payments"  # payment gateway (Razorpay) with automatic entry
FEATURE_REPORTS = "reports"                  # defaulters + monthly reports
FEATURE_REMINDERS = "reminders"              # WhatsApp rent reminders (counts as an alert)
FEATURE_NOTICES = "notices"                  # notice board + SMS to tenants (counts as an alert)

# Keys stay stable (stored in the database); names and prices are what customers see.
PLANS: dict[str, dict] = {
    "free": {
        "name": "Free",
        "price_monthly": 0,
        "max_rooms": 5,
        "max_tenants": 10,
        "alerts_per_month": 0,
        "features": [],
        "highlights": ["Up to 5 rooms", "Up to 10 tenants", "Room availability", "Tenant records & documents"],
    },
    "basic": {
        "name": "Starter",
        "price_monthly": 399,
        "max_rooms": 10,
        "max_tenants": 40,
        "alerts_per_month": 0,
        "features": [FEATURE_PAYMENTS],
        "highlights": ["Up to 10 rooms", "Up to 40 tenants", "Rent bills", "UPI QR payments", "Manual UTR entry & verification", "PDF receipts"],
    },
    "pro": {
        "name": "Growth",
        "price_monthly": 799,
        "max_rooms": 12,
        "max_tenants": 50,
        "alerts_per_month": 0,
        "features": [FEATURE_PAYMENTS, FEATURE_ONLINE_PAYMENTS, FEATURE_REPORTS],
        "highlights": ["Up to 12 rooms", "Up to 50 tenants", "Everything in Starter", "Online payment gateway with auto entry (coming soon)", "Reports & defaulters"],
    },
    "business": {
        "name": "Premium",
        "price_monthly": 1299,
        "max_rooms": 15,
        "max_tenants": 60,
        "alerts_per_month": 5,
        "features": [FEATURE_PAYMENTS, FEATURE_ONLINE_PAYMENTS, FEATURE_REPORTS, FEATURE_REMINDERS, FEATURE_NOTICES],
        "highlights": ["Up to 15 rooms", "Up to 60 tenants", "Everything in Growth", "5 tenant alerts / month (WhatsApp reminders, notices)"],
    },
    "unlimited": {
        "name": "Unlimited",
        "price_monthly": 2499,
        "max_rooms": None,
        "max_tenants": None,
        "alerts_per_month": None,  # unlimited
        "features": [FEATURE_PAYMENTS, FEATURE_ONLINE_PAYMENTS, FEATURE_REPORTS, FEATURE_REMINDERS, FEATURE_NOTICES],
        "highlights": ["Unlimited rooms", "Unlimited tenants", "Everything in Premium", "Unlimited tenant alerts", "Priority support"],
    },
}

PAID_PLANS = [key for key, plan in PLANS.items() if plan["price_monthly"] > 0]
BILLING_PERIODS = {1: 0, 3: 0, 6: 5, 12: 15}  # months -> discount percent
TRIAL_PLAN = "business"  # trial shows every feature (with Premium's limits)
TRIAL_DAYS = 14


def price_for(plan_key: str, months: int) -> int:
    if plan_key not in PAID_PLANS:
        raise HTTPException(status_code=422, detail="Choose a paid plan")
    if months not in BILLING_PERIODS:
        raise HTTPException(status_code=422, detail="Billing period must be 1, 3, 6 or 12 months")
    gross = PLANS[plan_key]["price_monthly"] * months
    return round(gross * (100 - BILLING_PERIODS[months]) / 100)


def effective_plan(hostel: models.Hostel, now: Optional[datetime] = None) -> str:
    """The plan whose limits apply right now (expired paid plans fall back to free)."""
    key = (hostel.subscription_plan or "free").lower()
    if key not in PLANS:
        key = "free"
    if key != "free":
        expires = getattr(hostel, "plan_expires_at", None)
        if expires is None or expires < (now or datetime.utcnow()):
            return "free"
    return key


def has_feature(hostel: models.Hostel, feature: str) -> bool:
    return feature in PLANS[effective_plan(hostel)]["features"]


def require_feature(feature: str):
    """FastAPI dependency: returns the hostel or raises 402 with an upgrade hint."""
    def dependency(hostel: models.Hostel = Depends(get_current_hostel)) -> models.Hostel:
        if not has_feature(hostel, feature):
            needed = next(PLANS[key]["name"] for key in PAID_PLANS if feature in PLANS[key]["features"])
            raise HTTPException(
                status_code=402,
                detail=f"This feature needs the {needed} plan or higher. Upgrade from the Plans page.",
            )
        return hostel
    return dependency


def enforce_limit(hostel: models.Hostel, kind: str, current_count: int) -> None:
    """Raise 402 when adding one more room/tenant would exceed the plan."""
    plan = PLANS[effective_plan(hostel)]
    limit = plan[f"max_{kind}"]
    if limit is not None and current_count >= limit:
        raise HTTPException(
            status_code=402,
            detail=f"Your {plan['name']} plan allows {limit} {kind}. Upgrade from the Plans page to add more.",
        )


def alerts_used(db, hostel_id: int, month_year: str) -> int:
    return db.query(models.AlertLog).filter(
        models.AlertLog.hostel_id == hostel_id, models.AlertLog.month_year == month_year,
    ).count()


def consume_alert(db, hostel: models.Hostel, kind: str) -> None:
    """Count one tenant alert (reminder batch or notice) against this month's quota, or raise 402."""
    month_year = datetime.utcnow().strftime("%Y-%m")
    plan = PLANS[effective_plan(hostel)]
    limit = plan["alerts_per_month"]
    if limit is not None and alerts_used(db, hostel.hostel_id, month_year) >= limit:
        raise HTTPException(
            status_code=402,
            detail=f"You have used all {limit} tenant alerts for this month on the {plan['name']} plan. "
                   "Upgrade to Unlimited or wait for next month.",
        )
    db.add(models.AlertLog(hostel_id=hostel.hostel_id, kind=kind, month_year=month_year))
