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
FEATURE_PAYMENTS = "payments"        # bills, UPI QR, tenant payment links, receipts, charges
FEATURE_REPORTS = "reports"          # defaulters + monthly reports
FEATURE_REMINDERS = "reminders"      # WhatsApp reminder batches
FEATURE_NOTICES = "notices"          # notice board + SMS

PLANS: dict[str, dict] = {
    "free": {
        "name": "Free",
        "price_monthly": 0,
        "max_tenants": 10,
        "max_rooms": 5,
        "features": [],
        "highlights": ["Up to 5 rooms", "Up to 10 tenants", "Room availability", "Tenant records & documents"],
    },
    "basic": {
        "name": "Basic",
        "price_monthly": 299,
        "max_tenants": 30,
        "max_rooms": 15,
        "features": [FEATURE_PAYMENTS],
        "highlights": ["Up to 15 rooms", "Up to 30 tenants", "Rent bills & UPI QR", "Tenant payment links", "PDF receipts", "Electricity & extra charges"],
    },
    "pro": {
        "name": "Pro",
        "price_monthly": 599,
        "max_tenants": 100,
        "max_rooms": 50,
        "features": [FEATURE_PAYMENTS, FEATURE_REPORTS, FEATURE_REMINDERS, FEATURE_NOTICES],
        "highlights": ["Up to 50 rooms", "Up to 100 tenants", "Everything in Basic", "WhatsApp reminders", "Reports & defaulters", "Notice board"],
    },
    "business": {
        "name": "Business",
        "price_monthly": 1199,
        "max_tenants": None,  # unlimited
        "max_rooms": None,
        "features": [FEATURE_PAYMENTS, FEATURE_REPORTS, FEATURE_REMINDERS, FEATURE_NOTICES],
        "highlights": ["Unlimited rooms", "Unlimited tenants", "Everything in Pro", "Priority support"],
    },
}

PAID_PLANS = [key for key, plan in PLANS.items() if plan["price_monthly"] > 0]
BILLING_PERIODS = {1: 0, 3: 0, 6: 5, 12: 15}  # months -> discount percent
TRIAL_PLAN = "pro"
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
