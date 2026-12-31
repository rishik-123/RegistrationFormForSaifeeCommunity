# Maktabat Hamidiyah – Marol | Membership Enrollment Portal

A full-stack membership registration, administrative review, and payment receipt verification portal built for the client of **Maktabat Hamidiyah – Marol** as a part of intenrship project.

## Tech Stack

- **Frontend:** React 18, Vite, TypeScript, React Router (`frontend/`)
- **Backend:** Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic v2 (`backend/`)
- **Database:** PostgreSQL (Neon Serverless Postgres in production / local Postgres or Docker)
- **File Storage:** Cloudinary (private `authenticated` uploads for payment receipts)
- **Workflow & Notifications:** Self-hosted n8n (`n8n/`), Brevo HTTP Email API, and WAHA WhatsApp HTTP API (`waha/`)

---

## Core Workflow

1. **Membership Registration (`/register`)**
   - Applicants submit Marol File No, ITS No, Flat/Floor/Wing, Contact Number (with country code flag selector and optional separate WhatsApp number), Email ID, and mandatory consent declaration.
   - Generates a unique Request ID (`MHM-YYYY-XXXXXXXX`), stores the application as `PENDING_ADMIN_APPROVAL`, saves the pending ticket in browser storage until approved, and triggers n8n confirmation notifications.
2. **Admin Portal (`/admin/login` & `/admin/dashboard`)**
   - Protected administrator login with signed Bearer tokens.
   - Filter applications by status, date range, or search query; export filtered records to **CSV** or **Excel (`.xlsx`)** for manual entry into the independent admin system.
   - **Approve** (requires explicit admin attestation that external manual entry is complete) or **Reject** (requires a rejection reason). Approval sends the personalised *Membership Enrollment Guidelines* via n8n.
3. **Payment & Receipt Upload (`/receipt-upload`)**
   - After completing payment externally via the official iJamaat App/Portal, approved applicants securely identify their application (`Request ID` + `ITS No`) and upload their receipt (JPEG, PNG, WEBP, or PDF up to 5 MB) to Cloudinary (`type="authenticated"`).
   - Status transitions to `RECEIPT_SUBMITTED` and notifies the verification team + applicant.
4. **In-Portal Payment Verification & Handoff**
   - Admins preview uploaded receipts directly inside `/admin/dashboard` via short-lived signed Cloudinary URLs and mark payments as `PAYMENT_VERIFIED` or `PAYMENT_REJECTED`.
   - Verified applications trigger user notifications and expose confirmed-booking data for the external receipt-generation team via `GET /api/v1/integrations/receipt-handoff/{request_id}`.

---

## Project Structure

```text
RegistrationForm/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # Public, Admin, and Integration FastAPI routers
│   │   ├── core/            # Settings, SQLAlchemy engine, auth & rate limiting
│   │   ├── integrations/    # Payment verification & receipt handoff adapters
│   │   ├── models/          # PostgreSQL ORM models (7 relational tables)
│   │   ├── schemas/         # Pydantic v2 validation schemas
│   │   └── services/        # Registration, Admin, Cloudinary, and n8n services
│   ├── tests/               # Pytest suite
│   ├── requirements.txt
│   └── .python-version
├── frontend/
│   ├── src/
│   │   ├── api/             # Typed API client with upload progress
│   │   ├── components/      # Layout, StatusBadge, CountryCodeSelect
│   │   ├── pages/           # Landing, Register, Success, Status, Receipt, Admin
│   │   └── utils/           # Browser ticket persistence helper
│   ├── vercel.json
│   └── package.json
├── n8n/
│   ├── Dockerfile
│   └── workflows/           # Importable n8n workflow JSONs
├── waha/
│   └── Dockerfile
├── docs/
│   └── INTEGRATION_AND_DEPLOYMENT.md
├── .env.example
└── docker-compose.yml
```

---

## Local Development

1. **Configure Environment:**
   Copy `.env.example` to `.env` and fill in your PostgreSQL, Cloudinary, Admin, and n8n values.

2. **Start Backend:**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
   ```
   - API Docs: `http://127.0.0.1:8000/docs`
   - Readiness Check: `http://127.0.0.1:8000/api/v1/health/ready`

3. **Start Frontend:**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   - Portal: `http://localhost:5173`
   - Admin Login: `http://localhost:5173/admin/login`

---

## Testing

- **Backend (`pytest`):**
  ```powershell
  .\backend\.venv\Scripts\python.exe -m pytest backend\tests -v
  ```
- **Frontend (`tsc` + `vite build`):**
  ```powershell
  cd frontend
  npm run build
  ```

---

## Security & Documentation

- All secrets are loaded via environment variables (`.env` is gitignored).
- Application lookup and receipt uploads require both `request_id` and matching `its_no` to prevent IDOR.
- Payment receipts are stored in Cloudinary as `authenticated` assets and accessed only via short-lived signed URLs for authenticated admins.
- See [`docs/INTEGRATION_AND_DEPLOYMENT.md`](docs/INTEGRATION_AND_DEPLOYMENT.md) for full integration contracts, database schema details, and deployment instructions.
