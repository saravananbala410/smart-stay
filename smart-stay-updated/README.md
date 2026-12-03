# 🏠 Smart-Stay — PG / Hostel Management System

Responsive React web app with a FastAPI backend. The production build can be installed from a mobile browser over HTTPS.

---

## 📁 Project Structure

```
smart-stay/
├── backend/          ← Python FastAPI (Server)
└── frontend/         ← React + Vite (UI)
```

---

## ⚡ SETUP — Step by Step (VS Code la pannanum)

### STEP 1 — Software Install pannu

1. **Python** → https://www.python.org/downloads/ (3.11+ version download pannu)
2. **Node.js** → https://nodejs.org/ (LTS version download pannu)
3. **PostgreSQL** → https://www.postgresql.org/download/ (illa na Supabase free cloud use pannalam)
4. **VS Code** → https://code.visualstudio.com/

---

### STEP 2 — Project open pannu (VS Code)

1. VS Code open pannu
2. File → Open Folder → `smart-stay` folder select pannu
3. Terminal open pannu: **View → Terminal** (or Ctrl + `)

---

### STEP 3 — Database create pannu

**Local PostgreSQL use pannuviyaa:**
```sql
-- pgAdmin or psql la run pannu:
CREATE DATABASE smartstay;
```

**OR Supabase free cloud (recommended for beginners):**
1. https://supabase.com → Sign up
2. New Project create pannu
3. Settings → Database → Connection string copy pannu

---

### STEP 4 — Backend setup

Terminal la **backend folder** ku po:
```bash
cd backend
```

Virtual environment create pannu:
```bash
python -m venv venv
```

Activate pannu:
```bash
# Windows:
venv\Scripts\activate

# Mac/Linux:
source venv/bin/activate
```

Packages install pannu:
```bash
pip install -r requirements.txt
```

`.env` file create pannu (`.env.example` copy pannu):
```bash
# Windows:
copy .env.example .env

# Mac/Linux:
cp .env.example .env
```

`.env` file open pannu and update:
```
DATABASE_URL=postgresql://postgres:yourpassword@localhost:5432/smartstay
SECRET_KEY=any-long-random-string-here
CLOUDINARY_CLOUD_NAME=your_cloud_name   ← cloudinary.com la free account
CLOUDINARY_API_KEY=your_key
CLOUDINARY_API_SECRET=your_secret
SMTP_EMAIL=yourgmail@gmail.com          ← optional, for forgot password
SMTP_PASSWORD=your_gmail_app_password
```

Backend start pannu:
```bash
uvicorn app.main:app --reload
```

✅ `http://localhost:8000` la open aagum!
✅ `http://localhost:8000/docs` la API documentation paakalam!

---

### STEP 5 — Frontend setup

New terminal open pannu (+ button click pannu terminal la):
```bash
cd frontend
npm install
npm run dev
```

✅ `http://localhost:5173` la app open aagum!

---

### STEP 6 — Cloudinary setup (File Upload)

1. https://cloudinary.com → Free account create pannu
2. Dashboard la **Cloud Name, API Key, API Secret** copy pannu
3. Backend `.env` la paste pannu

---

## Test on your phone

1. Start FastAPI from the backend folder with `uvicorn app.main:app --reload`.
2. Start Vite from the frontend folder with `npm run dev`. The Vite proxy keeps API calls and local photos on the same browser origin. Leave `VITE_API_URL` unset for this setup.
3. Connect the computer and phone to the same Wi-Fi and open `http://<computer-LAN-IP>:5173` on the phone.

For the installable experience, open the production HTTPS URL and use **Install app** or **Add to Home Screen** from the browser menu. Editing a tenant is under **Tenants → open a profile → Edit details**.

## Deploy to Cloudflare Containers

Deploy from the `smart-stay-updated` directory. `wrangler.toml` connects a Cloudflare Worker to the Docker image, which serves both React and FastAPI on one HTTPS origin. Use the pinned Wrangler version and a Cloudflare account with Workers Paid and Containers enabled. The deployment can run from the command line with Docker available or from Cloudflare Workers Builds using this directory as its root and `npm run deploy` as the deploy command.

Configure the Worker before directing traffic to it:

| Worker setting | Value |
| --- | --- |
| `DATABASE_URL` secret | Existing PostgreSQL connection string reachable from Cloudflare. Use its externally reachable TLS endpoint, including `sslmode=require` when required. |
| `SECRET_KEY` secret | Existing signing key for session continuity, or a new random key of at least 32 characters if reissuing sessions. |
| `FRONTEND_PUBLIC_URL` variable | Final HTTPS origin with no path. Payment links and password reset emails use this address. |
| Optional secrets and variables | Existing Resend, SMTP, Twilio and UPI settings as needed. |

After deployment, verify `/health`, sign-in, and a tenant profile using the HTTPS origin before switching traffic from the old deployment. New file uploads use PostgreSQL on Cloudflare. Existing Cloudinary URLs continue to work. Files previously stored on the Render filesystem must be exported and migrated if you need them on the new host. Preserve the existing database and signing key when switching hosts.

---

## 🔑 API Endpoints Summary

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/auth/register` | POST | Hostel register |
| `/auth/login` | POST | Login |
| `/auth/forgot-password` | POST | Password reset email |
| `/api/dashboard/stats` | GET | Dashboard numbers |
| `/api/rooms/` | GET/POST | List/Add rooms |
| `/api/rooms/rent-configuration/{type}` | PATCH | Update rent |
| `/api/tenants/` | GET/POST | List/Add tenants |
| `/api/tenants/{id}` | GET/PATCH | Profile/Update |
| `/api/tenants/{id}/payments` | GET | Payment history |
| `/api/payments/` | GET/POST | Payments |
| `/api/payments/generate-monthly` | POST | Auto-generate bills |
| `/api/reports/defaulters` | GET | Defaulters list |
| `/api/notices/` | GET/POST/DELETE | Notice board |

---

## ✅ Features

- 🔐 Secure JWT authentication
- 🏘️ Multi-tenant (multiple hostels)
- 📊 Dashboard with live stats
- 🛏️ Room management with occupancy tracking
- 💰 Dynamic rent configuration
- 👤 Tenant KYC (photo + Aadhaar PDF upload)
- 💳 Partial payment support with auto-arrears
- 📋 Defaulters report
- 📢 Notice board
- 📱 Mobile responsive UI

---

## 🐛 Common Issues

**"Module not found" error:**
```bash
pip install -r requirements.txt
```

**Database connection failed:**
- PostgreSQL service running a check pannu
- `.env` la DATABASE_URL correct a check pannu

**Port already in use:**
```bash
uvicorn app.main:app --reload --port 8001
```
