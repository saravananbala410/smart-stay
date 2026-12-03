"""
routers/tenants.py - Tenant CRUD
FIX #2: Active/Vacated strict separation
FIX #4: Photo URL fully resolved — handles both old paths and new paths
FIX #6: Welcome SMS on registration
"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import FileResponse, Response
from sqlalchemy import update
from sqlalchemy.orm import Session
from typing import Optional
from datetime import date
import logging
import os

from app.database import get_db
from app import models, schemas
from app.auth import get_current_hostel
from app.plans import enforce_limit
from app.billing import monthly_rent, payment_snapshots, tenant_account_totals
from app.utils.file_upload import (
    STORE_UPLOADS_IN_DATABASE, attachment_key, database_attachment, local_attachment_path,
    read_attachment, save_attachment,
)

router = APIRouter()
logger = logging.getLogger(__name__)

def resolve_attachment_url(photo_url: Optional[str]) -> Optional[str]:
    if not photo_url:
        return None
    if photo_url.startswith(("https://", "http://")):
        return photo_url
    clean = photo_url.lstrip("/")
    if not clean.startswith("uploads/"):
        clean = f"uploads/{clean}"
    return f"/{clean}"


def normalize_tenant_details(details: dict) -> dict:
    cleaned = details.copy()
    if "name" in cleaned:
        name = cleaned["name"].strip()
        if not 2 <= len(name) <= 100:
            raise HTTPException(status_code=422, detail="Enter a name between 2 and 100 characters")
        cleaned["name"] = name
    for field, label in (("phone", "Phone"), ("emergency_contact", "Emergency contact"), ("aadhaar_number", "Aadhaar number")):
        if field not in cleaned:
            continue
        value = cleaned[field] or ""
        if field == "emergency_contact" and not value.strip():
            cleaned[field] = None
            continue
        digits = "".join(char for char in value if char in "0123456789")
        minimum, maximum = (12, 12) if field == "aadhaar_number" else (10, 15)
        if not minimum <= len(digits) <= maximum or any(char not in "0123456789 +()-" for char in value):
            requirement = "12 digits" if minimum == maximum else "10 to 15 digits"
            raise HTTPException(status_code=422, detail=f"{label} must contain {requirement}")
        cleaned[field] = digits
    return cleaned


def ensure_aadhaar_available(db: Session, hostel_id: int, aadhaar_number: str, tenant_id: int | None = None):
    query = db.query(models.Tenant.tenant_id).filter(
        models.Tenant.hostel_id == hostel_id,
        models.Tenant.aadhaar_number == aadhaar_number,
        models.Tenant.status == models.TenantStatus.active,
    )
    if tenant_id is not None:
        query = query.filter(models.Tenant.tenant_id != tenant_id)
    if query.first():
        raise HTTPException(status_code=409, detail="An active tenant with this Aadhaar number already exists")


def _send_welcome_sms(tenant, hostel_name: str):
    """FIX #6: Send welcome SMS when a new tenant is registered."""
    sid   = os.getenv("TWILIO_SID")
    token = os.getenv("TWILIO_TOKEN")
    from_ = os.getenv("TWILIO_FROM")
    message = (
        f"Welcome to {hostel_name}! 🏠\n"
        f"Dear {tenant.name}, your registration is confirmed.\n"
        f"Room: {tenant.room.room_number if tenant.room else 'TBD'} | "
        f"Joining: {tenant.joining_date}\n"
        "Contact the hostel admin for any queries."
    )
    if sid and token and from_:
        try:
            from twilio.rest import Client
            client = Client(sid, token)
            digits = "".join(char for char in tenant.phone if char in "0123456789")
            phone = f"+91{digits}" if len(digits) == 10 else f"+{digits}"
            client.messages.create(body=message, from_=from_, to=phone)
        except Exception as e:
            logger.warning("Welcome SMS failed: %s", type(e).__name__)
    else:
        logger.info("Welcome SMS skipped; provider not configured")


@router.post("/", status_code=201)
async def create_tenant(
    background_tasks: BackgroundTasks,
    room_id          : int            = Form(...),
    name             : str            = Form(...),
    phone            : str            = Form(...),
    aadhaar_number   : str            = Form(...),
    emergency_contact: Optional[str]  = Form(None),
    joining_date     : date           = Form(...),
    photo      : Optional[UploadFile] = File(None),
    aadhaar_pdf: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_hostel: models.Hostel = Depends(get_current_hostel)
):
    hid = current_hostel.hostel_id
    enforce_limit(current_hostel, "tenants", db.query(models.Tenant).filter(
        models.Tenant.hostel_id == hid, models.Tenant.status == models.TenantStatus.active,
    ).count())

    details = normalize_tenant_details({
        "name": name, "phone": phone, "aadhaar_number": aadhaar_number,
        "emergency_contact": emergency_contact,
    })
    _get_available_room(db, hid, room_id)
    ensure_aadhaar_available(db, hid, details["aadhaar_number"])

    photo_attachment = await read_attachment(photo, pdf=False) if photo else None
    pdf_attachment = await read_attachment(aadhaar_pdf, pdf=True) if aadhaar_pdf else None
    files = {}
    database_files = []
    for attachment, folder in ((photo_attachment, "photos"), (pdf_attachment, "aadhaar")):
        if not attachment:
            continue
        if STORE_UPLOADS_IN_DATABASE:
            stored = database_attachment(attachment, folder)
            database_files.append(stored)
            files[folder] = stored.key
        else:
            files[folder] = await save_attachment(attachment, folder)

    lock_tenant_changes(db, hid)
    room = _get_available_room(db, hid, room_id)
    ensure_aadhaar_available(db, hid, details["aadhaar_number"])
    db.add_all(database_files)
    tenant = models.Tenant(
        hostel_id=hid, room_id=room_id, **details,
        photo_url=files.get("photos"), aadhaar_pdf_url=files.get("aadhaar"),
        joining_date=joining_date, status="Active"
    )
    db.add(tenant)
    room.occupied_beds = (room.occupied_beds or 0) + 1
    db.commit()
    db.refresh(tenant)
    background_tasks.add_task(_send_welcome_sms, tenant, current_hostel.name)
    return {"message": "Tenant added successfully", "tenant_id": tenant.tenant_id}


def lock_tenant_changes(db: Session, hostel_id: int):
    # Serialize occupancy and Aadhaar changes for this property on PostgreSQL and SQLite.
    db.execute(update(models.Hostel).where(models.Hostel.hostel_id == hostel_id)
               .values(hostel_id=models.Hostel.hostel_id))


def _get_room(db: Session, hostel_id: int, room_id: int):
    room = db.query(models.Room).filter(
        models.Room.room_id == room_id, models.Room.hostel_id == hostel_id,
    ).populate_existing().first()
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    return room


def _get_available_room(db: Session, hostel_id: int, room_id: int):
    room = _get_room(db, hostel_id, room_id)
    if (room.occupied_beds or 0) >= room.total_beds:
        raise HTTPException(status_code=409, detail="Room is full. Choose a room with a vacant bed.")
    return room


@router.get("/")
def list_tenants(
    search: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_hostel: models.Hostel = Depends(get_current_hostel)
):
    """FIX #2: Default to Active; Vacated tab passes status=Vacated explicitly."""
    query = db.query(models.Tenant).filter(
        models.Tenant.hostel_id == current_hostel.hostel_id
    )
    if search:
        query = query.filter(
            models.Tenant.name.ilike(f"%{search}%") |
            models.Tenant.phone.ilike(f"%{search}%")
        )
    query = query.filter(models.Tenant.status == (status or "Active"))

    result = []
    for t in query.order_by(models.Tenant.name, models.Tenant.tenant_id).all():
        result.append({
            "tenant_id"  : t.tenant_id,
            "name"       : t.name,
            "phone"      : t.phone,
            "status"     : t.status,
            "joining_date": t.joining_date,
            "vacated_date": t.vacated_date,
            "photo_url"  : resolve_attachment_url(t.photo_url),   # FIX #4
            "room"       : {"room_number": t.room.room_number, "sharing_type": t.room.sharing_type} if t.room else None
        })
    return result


@router.get("/{tenant_id}")
def get_tenant(
    tenant_id: int,
    db: Session = Depends(get_db),
    current_hostel: models.Hostel = Depends(get_current_hostel)
):
    t = db.query(models.Tenant).filter(
        models.Tenant.tenant_id == tenant_id,
        models.Tenant.hostel_id == current_hostel.hostel_id
    ).first()
    if not t:
        raise HTTPException(status_code=404, detail="Tenant not found")

    return {
        "tenant_id"        : t.tenant_id,
        "name"             : t.name,
        "phone"            : t.phone,
        "aadhaar_number"   : t.aadhaar_number,
        "emergency_contact": t.emergency_contact,
        "photo_url"        : resolve_attachment_url(t.photo_url),          # FIX #4
        "aadhaar_pdf_url"  : (
            resolve_attachment_url(t.aadhaar_pdf_url)
            if t.aadhaar_pdf_url and t.aadhaar_pdf_url.startswith(("http://", "https://"))
            else f"/api/tenants/{tenant_id}/aadhaar" if t.aadhaar_pdf_url else None
        ),
        "joining_date"     : t.joining_date,
        "vacated_date"     : t.vacated_date,
        "status"           : t.status,
        "room"             : {
            "room_id": t.room.room_id, "room_number": t.room.room_number,
            "sharing_type": t.room.sharing_type, "base_rent": t.room.base_rent
        } if t.room else None
    }



@router.get("/{tenant_id}/aadhaar")
def download_aadhaar(
    tenant_id: int,
    db: Session = Depends(get_db),
    current_hostel: models.Hostel = Depends(get_current_hostel),
):
    stored_url = db.query(models.Tenant.aadhaar_pdf_url).filter_by(
        tenant_id=tenant_id, hostel_id=current_hostel.hostel_id,
    ).scalar()
    if not stored_url:
        raise HTTPException(status_code=404, detail="Attachment not found")
    key = attachment_key(stored_url, "aadhaar")
    headers = {
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        "Content-Disposition": 'attachment; filename="aadhaar.pdf"',
    }
    stored = db.get(models.TenantAttachment, key)
    if stored is not None:
        return Response(stored.content, media_type="application/pdf", headers=headers)
    return FileResponse(local_attachment_path(key), media_type="application/pdf", headers=headers)


@router.patch("/{tenant_id}")
def update_tenant(
    tenant_id: int,
    payload: schemas.TenantUpdate,
    db: Session = Depends(get_db),
    current_hostel: models.Hostel = Depends(get_current_hostel)
):
    hid = current_hostel.hostel_id
    lock_tenant_changes(db, hid)
    t = db.query(models.Tenant).filter(
        models.Tenant.tenant_id == tenant_id,
        models.Tenant.hostel_id == hid,
    ).first()
    if not t:
        raise HTTPException(status_code=404, detail="Tenant not found")

    changes = payload.model_dump(exclude_unset=True, exclude={"room_id", "status"})
    for field in ("name", "phone", "aadhaar_number", "joining_date"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=422, detail=f"{field.replace('_', ' ').capitalize()} is required")
    changes = normalize_tenant_details(changes)

    was_active = t.status == models.TenantStatus.active
    status = models.TenantStatus(payload.status.value) if payload.status else t.status
    is_active = status == models.TenantStatus.active
    room_id = payload.room_id if payload.room_id is not None else t.room_id
    is_moving = room_id != t.room_id
    if is_active and (is_moving or not was_active):
        if room_id is None:
            raise HTTPException(status_code=422, detail="Assign a room before reactivating this tenant")
        new_room = _get_available_room(db, hid, room_id)
        new_room.occupied_beds = (new_room.occupied_beds or 0) + 1
    elif is_moving:
        _get_room(db, hid, room_id)

    aadhaar = changes.get("aadhaar_number", t.aadhaar_number)
    if is_active and (not was_active or aadhaar != t.aadhaar_number):
        ensure_aadhaar_available(db, hid, aadhaar, t.tenant_id)

    vacated_date = (date.today() if was_active else t.vacated_date) if not is_active else None
    if vacated_date and changes.get("joining_date", t.joining_date) > vacated_date:
        raise HTTPException(status_code=422, detail="Joining date must be on or before the vacated date")
    if was_active and (is_moving or not is_active) and t.room:
        t.room.occupied_beds = max(0, (t.room.occupied_beds or 0) - 1)
    t.status = status
    t.room_id = room_id
    t.vacated_date = vacated_date
    for field, value in changes.items():
        setattr(t, field, value)

    db.commit()
    return {"message": "Tenant updated successfully"}


@router.get("/{tenant_id}/payments")
def get_tenant_payments(
    tenant_id: int,
    db: Session = Depends(get_db),
    current_hostel: models.Hostel = Depends(get_current_hostel)
):
    hid = current_hostel.hostel_id
    t = db.query(models.Tenant).filter(
        models.Tenant.tenant_id == tenant_id,
        models.Tenant.hostel_id == hid
    ).first()
    if not t:
        raise HTTPException(status_code=404, detail="Tenant not found")

    payments = db.query(models.Payment).filter(
        models.Payment.tenant_id == tenant_id,
        models.Payment.hostel_id == hid
    ).order_by(models.Payment.month_year.desc()).all()
    snapshots = payment_snapshots(db, payments)

    today = date.today()
    current_monthly_rent = monthly_rent(t, today.strftime("%Y-%m"), db, hid)

    active_until = t.vacated_date or today
    months_active       = max(0, (active_until.year - t.joining_date.year) * 12 + (active_until.month - t.joining_date.month) + 1)
    cumulative_rent_due = round(sum(p.due_amount for p in payments), 2)
    totals = tenant_account_totals(db, hid, tenant_id)

    transactions = db.query(models.PaymentTransaction).filter(
        models.PaymentTransaction.tenant_id == tenant_id,
        models.PaymentTransaction.hostel_id == hid
    ).order_by(models.PaymentTransaction.paid_at.desc()).all()

    return {
        "tenant_name"         : t.name,
        "joining_date"        : t.joining_date,
        "months_active"       : months_active,
        "monthly_rent"        : current_monthly_rent,
        "cumulative_rent_due" : cumulative_rent_due,
        "total_paid"          : totals["total_paid"],
        "total_due"           : totals["total_billed"],
        "outstanding_balance" : totals["outstanding"],
        "credit_balance"      : totals["credit"],
        "ledger_summary"      : f"Billed: ₹{totals['total_billed']:,.0f} | Paid: ₹{totals['total_paid']:,.0f} | Remaining: ₹{totals['outstanding']:,.0f}",
        "total_pending"       : totals["outstanding"],
        "payments": [
            {
                "payment_id"        : p.payment_id,
                "month_year"        : p.month_year,
                "due_amount"        : p.due_amount,
                "electricity_amount": p.electricity_amount,
                "additional_amount" : p.additional_amount,
                "total_due"         : snapshots[p.payment_id]["current_charges"],
                "arrears"           : snapshots[p.payment_id]["opening_balance"],
                "opening_credit"    : snapshots[p.payment_id]["opening_credit"],
                "payable"           : snapshots[p.payment_id]["payable"],
                "amount_paid"       : p.amount_paid,
                "balance"           : snapshots[p.payment_id]["balance"],
                "credit"            : snapshots[p.payment_id]["credit"],
                "payment_status"    : snapshots[p.payment_id]["status"],
                "transaction_id"    : p.transaction_id,
                "payment_date"      : p.payment_date,
                "is_advance"        : p.is_advance
            }
            for p in payments
        ],
        "transactions": [
            {
                "txn_id"        : tx.txn_id,
                "amount"        : tx.amount,
                "month_year"    : tx.month_year,
                "transaction_id": tx.transaction_id,
                "note"          : tx.note,
                "status"        : tx.status,
                "source"        : tx.source,
                "paid_at"       : tx.paid_at
            }
            for tx in transactions
        ]
    }
