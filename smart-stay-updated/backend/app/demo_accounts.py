"""
demo_accounts.py - One login per plan, for developers/testers to check every plan.

Enabled only when the DEMO_ACCOUNTS_PASSWORD environment variable is set (12+ characters).
Runs at startup and is safe to re-run: it creates missing accounts, keeps their plan active,
and resets their password to the env value. Remove the env var to stop maintaining them
(existing demo accounts then simply expire to Free after their plan date).

Logins: demo-<plan>@example.com  e.g. demo-free@example.com, demo-basic@example.com ...
"""

import logging
import os
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app import models
from app.auth import hash_password, verify_password
from app.plans import PLANS

logger = logging.getLogger(__name__)

DEMO_DOMAIN = "example.com"


def demo_email(plan_key: str) -> str:
    return f"demo-{plan_key}@{DEMO_DOMAIN}"


def _seed_property(db: Session, hostel: models.Hostel) -> None:
    """Two rooms and two tenants so every page has something to show."""
    rooms = []
    for number, beds, rent in (("101", 2, 6000), ("102", 3, 5000)):
        room = models.Room(
            hostel_id=hostel.hostel_id, room_number=number, sharing_type=str(beds),
            base_rent=rent, total_beds=beds, occupied_beds=0,
        )
        db.add(room)
        rooms.append(room)
    db.flush()
    joined = date.today().replace(day=1)
    for i, (name, phone) in enumerate((("Demo Tenant One", "9000000001"), ("Demo Tenant Two", "9000000002"))):
        room = rooms[i]
        db.add(models.Tenant(
            hostel_id=hostel.hostel_id, room_id=room.room_id, name=name, phone=phone,
            aadhaar_number=f"99990000000{i + 1}", joining_date=joined,
            status=models.TenantStatus.active,
        ))
        room.occupied_beds += 1


def ensure_demo_accounts(db: Session) -> list[str]:
    password = os.getenv("DEMO_ACCOUNTS_PASSWORD", "")
    if not password:
        return []
    if len(password) < 12:
        logger.warning("DEMO_ACCOUNTS_PASSWORD is shorter than 12 characters; demo accounts not created")
        return []

    emails = []
    for key, plan in PLANS.items():
        email = demo_email(key)
        hostel = db.query(models.Hostel).filter(models.Hostel.email == email).first()
        if hostel is None:
            hostel = models.Hostel(
                name=f"Demo {plan['name']} PG", owner_name="Demo Developer", email=email,
                password_hash=hash_password(password), upi_id="demo@upi",
            )
            db.add(hostel)
            db.flush()
            _seed_property(db, hostel)
        elif not verify_password(password, hostel.password_hash):
            hostel.password_hash = hash_password(password)
        hostel.subscription_plan = key
        hostel.plan_expires_at = None if key == "free" else datetime.utcnow() + timedelta(days=365)
        emails.append(email)
    db.commit()
    logger.info("Demo accounts ready: %s", ", ".join(emails))
    return emails
