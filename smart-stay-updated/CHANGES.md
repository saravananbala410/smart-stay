# Smart-Stay v4.1 — New plan pricing, alert quota, developer test logins

| Plan (key) | ₹/month | Rooms | Active tenants | What it unlocks |
|---|---|---|---|---|
| Free (`free`) | 0 | 5 | 10 | Rooms, availability, tenant records |
| Starter (`basic`) | 399 | 10 | 40 | Bills, UPI QR, manual UTR entry, receipts. **No gateway, no alerts** |
| Growth (`pro`) | 799 | 12 | 50 | + online payment gateway (coming soon), reports. **No alerts** |
| Premium (`business`) | 1299 | 15 | 60 | + WhatsApp reminders & notices, **5 alerts/month** |
| Unlimited (`unlimited`) | 2499 | ∞ | ∞ | Everything, unlimited alerts |

- An "alert" = one WhatsApp reminder batch or one notice post. Counted per calendar month (`alert_logs` table).
- Trial (14 days) is now Premium. Existing hostels keep their current plan key.
- Platform admin can set any hostel's plan from `/platform-admin` (testing / complimentary accounts).
- `DEMO_ACCOUNTS_PASSWORD` env: creates `demo-<plan>@example.com` logins with sample data at startup.

---

# Smart-Stay v4.0 — Subscriptions, payment verification, password reset fixes

## Bug fixes
- **Server crashed on deploy**: `requests` was imported by the email module but missing from
  `requirements.txt`, so the Docker image failed at startup. Added.
- **Forgot password link pointed to localhost** when `FRONTEND_URL` was unset. The link now uses
  `FRONTEND_PUBLIC_URL`/`FRONTEND_URL`, else the browser's Origin *only if* it is in `ALLOWED_ORIGINS`
  (a forged Origin can't redirect the token to another site).
- **Tenant payments were invisible to the admin**: they sat in the 4th tab, filtered by month.
  Now a "payments waiting for you" panel sits on top of Home and Payments (all months, refreshes
  every 30 s) showing tenant, amount, **transaction ID, payment date and submission time**, with
  Received / Not received buttons.

## Payments
- Tenant enters the UPI transaction ID **and payment date**; the verified transaction is logged on that date.
- A transaction ID already recorded is rejected at submission time.
- **Permanent tenant pay link** (`/t/<token>`): Tenant profile → "Send pay link" opens WhatsApp.
  The tenant bookmarks it and it always opens the current bill; no need to send a new link each month.
- Transaction log shows Transaction ID and whether the tenant paid by UPI or the admin recorded it.

## Subscriptions (prices and limits in `backend/app/plans.py`)
| Plan | ₹/month | Rooms | Active tenants | Features |
|---|---|---|---|---|
| Free | 0 | 5 | 10 | Rooms, availability, tenant records |
| Basic | 299 | 15 | 30 | + bills, UPI QR, pay links, receipts, charges |
| Pro | 599 | 50 | 100 | + WhatsApp reminders, reports, notices |
| Business | 1199 | ∞ | ∞ | everything |

6 months −5%, 12 months −15%. New sign-ups and existing accounts get a 14-day Pro trial;
an expired plan falls back to Free (data is kept, paid features lock).
Purchase: Plans page → UPI QR to `PLATFORM_UPI_ID` → owner submits UTR → you approve at
`/platform-admin` (emails in `PLATFORM_ADMIN_EMAILS`). Renewing the same plan extends from the current expiry.

---

# Smart-Stay v2.0 — Bug Fixes & New Features

## Bug Fixes

### 1. Payment Amount Calculation (Bug Fix)
- **Problem**: Payment page wasn't showing correct amount per tenant
- **Fix**: `payments.py` → `get_total_due_for_tenant()` calculates:
  - Base rent + Electricity share + Additional charges share
  - Joining date: Jan 10, 2026 → Today Apr 10, 2026 = 4 months × ₹7000 = ₹28000
  - Already paid ₹14000 → Balance = ₹14000 ✅

### 2. Active/Vacated Tenant Separation (Bug Fix)
- **Problem**: All tenants shown together
- **Fix**: `Tenants.jsx` has Active/Vacated tabs
- Backend records `vacated_date` when tenant is marked vacated

### 3. No Duplicate Payment Entries (Bug Fix)
- **Problem**: Multiple payments adding duplicate rows
- **Fix**: One record per tenant per month. Extra payments just add to `amount_paid`

### 4. Tenant Photo Display (Bug Fix)
- **Problem**: Photo not showing — shows "RA" initials instead of image
- **Fix**: 
  - `file_upload.py` now saves locally if Cloudinary not configured
  - Frontend uses CSS `display:none/flex` trick — letter only shows if image fails
  - `onError` handler properly reveals fallback

### 5. Dashboard Details (Enhancement)
- Added: Hostel image + address banner at top
- Added: Vacant rooms list (which room has how many free beds)
- Added: Occupancy summary (Active, Vacated, Vacant beds)
- Added: "Edit Hostel Info" modal to set address + image URL

### 6. Notice Board SMS (Enhancement)
- **Problem**: Notice posted but tenants not notified
- **Fix**: `notices.py` calls `send_sms_to_tenants()` on every new notice
- Uses **Twilio** if configured in `.env`, otherwise logs to console
- To enable: Add `TWILIO_SID`, `TWILIO_TOKEN`, `TWILIO_FROM` to `.env`

### 7. Electricity Bill (New Feature)
- New model: `ElectricityBill` (room-wise, per month)
- New API: `POST /api/charges/electricity`
- Room 101, ₹3000, 6 active tenants → ₹500 each auto-split
- Updates existing payment records immediately
- Admin can change each month (upsert logic)

### 8. Add Feature / Custom Charges (New Feature)
- New model: `AdditionalCharge` (hostel-wide, per month)
- New API: `POST /api/charges/additional`
- Admin types "Water" + ₹1000 → splits across ALL active tenants
- Multiple charges supported (Water + Internet + Maintenance, etc.)

### 9. Bill Report (Enhancement)
- `Reports.jsx` completely rewritten
- Shows hostel name + address in header
- Electricity bill table with per-tenant breakdown
- Additional charges table
- Tenant-wise payment table with: Rent | Electricity | Other | Arrears | Total Due | Paid | Balance | Date
- Grand totals row
- **Print to PDF** button with proper print CSS

---

## New Files
- `backend/app/routers/electricity.py` — Electricity & Additional Charges API
- `backend/app/models.py` — Added `ElectricityBill`, `AdditionalCharge`, `vacated_date`, `address`, `image_url`

## New API Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/charges/electricity` | Set room electricity bill |
| GET  | `/api/charges/electricity` | List electricity bills |
| POST | `/api/charges/additional`  | Add water/internet/etc charge |
| GET  | `/api/charges/additional`  | List additional charges |
| PATCH| `/api/dashboard/hostel-info` | Update hostel address & image |

## Setup Notes
- Run `pip install -r requirements.txt` (added `python-dateutil`)
- The new DB tables auto-create on first `uvicorn` start
- For SMS: Add Twilio credentials to `.env`
- For real image hosting: Add Cloudinary credentials to `.env`
