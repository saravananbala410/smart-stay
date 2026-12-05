"""
Smart-Stay PG/Hostel Management System
FastAPI Backend - Main Entry Point
v3.0 — All 9 fixes + bonus features applied
"""

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
import os
from pathlib import Path
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from app import models
from app.plans import TRIAL_DAYS, TRIAL_PLAN
from app.database import engine, Base, get_db
from app.routers import hostels, rooms, tenants, payments, dashboard, reports, notices, feedback, subscription
from app.routers.electricity import router as electricity_router
from app.routers.invoices    import router as invoices_router
from app.utils.file_upload import UPLOAD_DIR, attachment_key, local_attachment_path

def _ensure_runtime_schema():
    """Small backwards-compatible migration for existing local databases."""
    additions = {
        "hostels": {
            "address": "VARCHAR(500)",
            "image_url": "VARCHAR(500)",
            "upi_id": "VARCHAR(150)",
            "payment_due_day": "INTEGER DEFAULT 5",
            "reset_token": "VARCHAR(255)",
            "reset_token_expiry": "TIMESTAMP",
            "plan_expires_at": "TIMESTAMP",
        },
        "rooms": {
            "occupied_beds": "INTEGER DEFAULT 0",
        },
        "tenants": {
            "vacated_date": "DATE",
            "photo_url": "VARCHAR(500)",
            "aadhaar_pdf_url": "VARCHAR(500)",
            "pay_token": "VARCHAR(80)",
        },
        "payments": {
            "electricity_amount": "FLOAT DEFAULT 0",
            "additional_amount": "FLOAT DEFAULT 0",
            "arrears": "FLOAT DEFAULT 0",
            "payment_date": "TIMESTAMP",
            "transaction_id": "VARCHAR(100)",
            "is_advance": "BOOLEAN DEFAULT FALSE",
            "created_at": "TIMESTAMP",
        },
        "payment_transactions": {
            "payment_id": "INTEGER",
            "transaction_id": "VARCHAR(100)",
            "note": "VARCHAR(255)",
            "status": "VARCHAR(20) NOT NULL DEFAULT 'RECEIVED'",
            "source": "VARCHAR(20) NOT NULL DEFAULT 'MANUAL'",
            "paid_at": "TIMESTAMP",
        },
        "payment_requests": {
            "payment_id": "INTEGER",
            "public_token": "VARCHAR(80)",
            "requested_amount": "FLOAT DEFAULT 0",
            "status": "VARCHAR(20) DEFAULT 'PENDING'",
            "payer_reference": "VARCHAR(100)",
            "paid_on": "DATE",
            "submitted_at": "TIMESTAMP",
            "failure_reason": "VARCHAR(255)",
            "created_at": "TIMESTAMP",
            "updated_at": "TIMESTAMP",
            "verified_at": "TIMESTAMP",
        },
        "electricity_bills": {
            "per_tenant": "FLOAT DEFAULT 0",
        },
        "additional_charges": {
            "room_number": "VARCHAR(20)",
            "per_tenant": "FLOAT DEFAULT 0",
        },
    }
    with engine.begin() as connection:
        inspector = inspect(connection)
        tables = set(inspector.get_table_names())
        for table, columns in additions.items():
            if table not in tables:
                continue
            present = {column["name"] for column in inspector.get_columns(table)}
            for name, sql_type in columns.items():
                if name not in present:
                    connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))
                    if (table, name) == ("hostels", "plan_expires_at"):
                        # Existing accounts predate subscriptions: give them the same
                        # trial new sign-ups get, so nobody loses features overnight.
                        connection.execute(
                            text("UPDATE hostels SET subscription_plan = :plan, plan_expires_at = :until "
                                 "WHERE subscription_plan IS NULL OR subscription_plan = 'free'"),
                            {"plan": TRIAL_PLAN, "until": datetime.utcnow() + timedelta(days=TRIAL_DAYS)},
                        )


Base.metadata.create_all(bind=engine)
_ensure_runtime_schema()
try:
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_payment_tenant_month_idx "
            "ON payments (hostel_id, tenant_id, month_year)"
        ))
except Exception as exc:
    print(f"[database] Payment uniqueness index skipped or failed: {exc}")

try:
    from app.database import SessionLocal
    from app.demo_accounts import ensure_demo_accounts
    with SessionLocal() as _session:
        ensure_demo_accounts(_session)
except Exception as exc:
    print(f"[demo] Demo accounts skipped: {exc}")

for directory in ("photos", "aadhaar"):
    (UPLOAD_DIR / directory).mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="Smart-Stay API",
    description="Multi-tenant PG/Hostel Management System v3.0",
    version="3.0.0"
)

allowed_origins = [item.strip() for item in os.getenv(
    "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",") if item.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

@app.get("/uploads/photos/{name}", include_in_schema=False)
def uploaded_photo(name: str, db: Session = Depends(get_db)):
    key = attachment_key(f"photos/{name}", "photos")
    image_types = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
        ".webp": "image/webp", ".gif": "image/gif", ".avif": "image/avif",
        ".heic": "image/heic", ".heif": "image/heif", ".bmp": "image/bmp",
    }
    media_type = image_types.get(Path(name).suffix.lower(), "application/octet-stream")
    headers = {"X-Content-Type-Options": "nosniff"}
    stored = db.get(models.TenantAttachment, key)
    if stored is not None:
        return Response(stored.content, media_type=media_type, headers=headers)
    return FileResponse(local_attachment_path(key), media_type=media_type, headers=headers)

app.include_router(hostels.router,      prefix="/auth",             tags=["Auth"])
app.include_router(dashboard.router,    prefix="/api/dashboard",    tags=["Dashboard"])
app.include_router(rooms.router,        prefix="/api/rooms",        tags=["Rooms"])
app.include_router(tenants.router,      prefix="/api/tenants",      tags=["Tenants"])
app.include_router(payments.router,     prefix="/api/payments",     tags=["Payments"])
app.include_router(reports.router,      prefix="/api/reports",      tags=["Reports"])
app.include_router(notices.router,      prefix="/api/notices",      tags=["Notices"])
app.include_router(electricity_router,  prefix="/api/charges",      tags=["Charges"])
app.include_router(invoices_router,     prefix="/api/invoice",      tags=["Invoice"])
app.include_router(feedback.router,     prefix="/api/feedback",     tags=["Feedback"])
app.include_router(subscription.router, prefix="/api/subscription", tags=["Subscription"])
app.include_router(subscription.platform_router, prefix="/api/platform", tags=["Platform admin"])

@app.get("/health")
def health():
    """Verify that the API can reach its configured database without exposing credentials."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {
        "status": "healthy",
        "database": engine.url.get_backend_name(),
    }


frontend_dist = Path(os.getenv("FRONTEND_DIST", Path(__file__).resolve().parents[2] / "frontend" / "dist"))
if (frontend_dist / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="frontend-assets")

    @app.get("/manifest.webmanifest", include_in_schema=False)
    @app.get("/sw.js", include_in_schema=False)
    @app.get("/icon-192.png", include_in_schema=False)
    @app.get("/icon-512.png", include_in_schema=False)
    def frontend_install_asset(request: Request):
        return FileResponse(frontend_dist / request.url.path.lstrip("/"), headers={"Cache-Control": "no-cache"})

    @app.get("/", include_in_schema=False)
    @app.get("/login", include_in_schema=False)
    @app.get("/register", include_in_schema=False)
    @app.get("/forgot-password", include_in_schema=False)
    @app.get("/reset-password", include_in_schema=False)
    @app.get("/rooms", include_in_schema=False)
    @app.get("/tenants", include_in_schema=False)
    @app.get("/tenants/{tenant_id:int}", include_in_schema=False)
    @app.get("/reports", include_in_schema=False)
    @app.get("/payments", include_in_schema=False)
    @app.get("/pay/{token}", include_in_schema=False)
    @app.get("/t/{token}", include_in_schema=False)
    @app.get("/plans", include_in_schema=False)
    @app.get("/platform-admin", include_in_schema=False)
    def frontend():
        return FileResponse(frontend_dist / "index.html", headers={"Cache-Control": "no-cache"})
else:
    @app.get("/")
    def root():
        return {"message": "Smart-Stay API is running", "docs": "/docs"}
