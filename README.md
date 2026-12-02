# Idea2Proof — Pre-Launch Demand Validation & Startup Funding Guidance (India)

**Prove it before you build it.**

Idea2Proof helps Indian food, craft, and consumer product founders validate real buyer demand before investing in inventory. Founders upload 1 to 3 product variants, collect verified votes, Van Westendorp pricing answers, and non-binding pledges, receive a 0–100 Demand Score with a Go / Tweak / Stop verdict, run a 5,000-run Monte Carlo profit simulation, follow category compliance checklists, match 22+ Indian government schemes, generate a Pitch Pack PDF, and accept opt-in VC or incubator introductions.

> **Business Rules**
> - Idea2Proof **never holds investor money** and **never sells equity shares**. It makes introductions only.
> - Idea2Proof **never collects or uses Aadhaar**.
> - Voter pledges are **non-binding promises to buy**; no real money moves for pledges in this build.

---

## Screenshots (Light & Dark Mode — WCAG AA Verified)

| Editorial Landing (Light) | Editorial Landing (Dark) |
| --- | --- |
| ![Landing Light](docs/screenshots/landing-light.png) | ![Landing Dark](docs/screenshots/landing-dark.png) |

| Flagship Results & Score Lab (Dark) | Compliance & Documents (Dark) |
| --- | --- |
| ![Results Dark](docs/screenshots/results-dark.png) | ![Compliance Dark](docs/screenshots/compliance-dark.png) |

| Funding Hub & Schemes (Dark) | Admin Console (Dark) |
| --- | --- |
| ![Funding Dark](docs/screenshots/funding-dark.png) | ![Admin Dark](docs/screenshots/admin-dark.png) |

---

## Quick Start (Fresh Clone)

### Option A — Docker Compose (Recommended)
```bash
git clone https://github.com/MadhumitaRamesh/idea2proof.git
cd idea2proof
cp .env.example .env
make setup
make dev      # starts PostgreSQL 16, Mailpit (8025), FastAPI (8000), Vite (5173)
make migrate
make seed
```

### Option B — Local Python 3.12 + Node 22 + PostgreSQL
```bash
cp .env.example .env
# Ensure PostgreSQL 16 (or 14+) is running with pg_trgm enabled and matches DATABASE_URL in .env
make setup
make migrate
make seed
make dev
```

- **Web App**: `http://localhost:5173`
- **Admin Login (2FA)**: `http://localhost:5173/admin/login`
- **FastAPI OpenAPI Docs**: `http://localhost:8000/docs`
- **Mailpit Inbox (Docker)**: `http://localhost:8025`

---

## Demo Logins (Development Only)

> **Password Policy & Security Notice**: These seeded accounts exist **only for local development and demo review**. Never use seeded demo credentials in staging or production. Create production admins securely via `make create-admin` (prompts for password via `getpass`, never stored in shell history) or first-run `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD`.

| Role | Login Page | Email | Password | What It Shows |
| --- | --- | --- | --- | --- |
| **Super Admin** | `/admin/login` (2FA) | `admin@idea2proof.dev` | `AdminProof123` | Full analytics, founders, moderation, docs, partners, fraud, audit logs, settings |
| **Verifier** | `/admin/login` (2FA) | `verifier@idea2proof.dev` | `VerifierProof123` | Founder PAN & compliance document verification only (strict RBAC) |
| **Moderator** | `/admin/login` (2FA) | `moderator@idea2proof.dev` | `ModeratorProof123` | Idea moderation & fraud flags only (strict RBAC) |
| **Flagship Founder (Gate 5 — Funds)** | `/login` | `founder1@idea2proof.dev` | `FounderProof123` | *Nilgiri Single-Estate Spiced Cold Brew Concentrate* (Food & Beverage, 148 votes, Go verdict, Score > 75, Price Lab, Risk Sim, Financial Plan, 3 doc states: `approved`, `pending`, `reupload requested`, ready for Funds Check & Schemes) |
| **Founder (Live & Partner-Ready)** | `/login` | `founder2@idea2proof.dev` | `FounderProof123` | Live strong & funding-ready consumer ideas |
| **Voter (Community)** | `/login` | `voter001@idea2proof.dev` | `VoterProof123` | Explore swipe deck, voting, pricing, pledges, rewards |
| **Partner (VC — Kaveri Seed)** | `/login` | `partner1@idea2proof.dev` | `PartnerProof123` | Anonymous deal flow & opt-in founder introductions |
| **Partner (Incubator — Madras Craft)** | `/login` | `partner2@idea2proof.dev` | `PartnerProof123` | Anonymous deal flow & opt-in founder introductions |

Run `make seed` anytime (idempotent and safe to run twice), or `make reset-demo` to wipe and reseed demo rows only without touching real accounts.

---

## What Is Real vs. Sandbox Mode

| Capability | Default Dev Mode | Real Production Mode | Setup Guide |
| --- | --- | --- | --- |
| PostgreSQL 16 + `pg_trgm`, Triggers, Views, Row Locks | **Real** | **Real** | Always real (`docs/DATA_AUDIT.md`) |
| Argon2id, JWT + Single-Flight Rotating Refresh Cookies, Cross-Tab Logout, RBAC, Fernet PAN Encryption | **Real** | **Real** | Always real |
| Demand Score, Bootstrap 90% CI, VADER Sentiment, Van Westendorp Price Lab, NumPy 5,000-Run Risk Simulator | **Real** | **Real** | Always real |
| ReportLab PDFs (Invoices, Pitch Packs, Certificates) | **Real** | **Real** | Always real |
| 22 Official Indian Govt Schemes & Category Compliance Guide | **Real** | **Real** | Official portals verified (`Verify on the official site` tagged where state-specific) |
| Email OTP | **Test mode** (Mailpit / local fallback badge) | **Real SMTP** (Gmail App Password, Brevo, SES, etc.) | `docs/INTEGRATIONS.md` + `make test-email` |
| Phone OTP | **Test mode** (`SMS_MODE=console`) | **Real SMS** (`twilio_verify` or `msg91` with E.164 `+91` norm) | `docs/INTEGRATIONS.md` + `make test-sms` |
| PAN Verification | **Sandbox** (`format_only` + Verifier review) | `PAN_MODE=sandbox_api` | `docs/INTEGRATIONS.md` |
| Founder Subscription Payments | **Test mode** (`mock`) | `PAYMENT_MODE=razorpay_test` | `docs/INTEGRATIONS.md` |
| Account Aggregator Funds Check | **Sandbox** (`self_declared` or `/mock-aa`) | `FUNDS_MODE=aa_provider` | `docs/INTEGRATIONS.md` |

---

## Commands (`Makefile`)

- `make setup` — Creates `.env`, Python 3.12 venv, installs backend & frontend dependencies.
- `make migrate` — Runs Alembic database migrations (`alembic upgrade head`).
- `make seed` — Runs idempotent demo seed (`python -m app.seed`: 313 users, 7 ideas including flagship Gate 5 F&B idea, 450 responses).
- `make reset-demo` — Wipes and reseeds **only** demo data (`is_demo=True`), preserving any real users/ideas.
- `make create-admin EMAIL=... NAME=... ROLE=super_admin|verifier|moderator` — Securely creates or promotes an admin (prompts password via `getpass`).
- `make test-email TO=you@example.com` — Sends a real test OTP email via configured SMTP (or reports exact provider error).
- `make test-sms TO=+91XXXXXXXXXX` — Sends a real test OTP SMS via configured `SMS_MODE` (or reports exact provider error).
- `make dev` — Starts Docker Compose (or local uvicorn + Vite fallback).
- `make lint` — Runs `ruff check`, `ruff format --check`, `eslint`, and `prettier --check`.
- `make test` — Runs `pytest` (backend) and `vitest` (frontend).
- `make reset` — Downgrades, re-migrates, and re-seeds the database cleanly.

---

## Documentation

- [`docs/PLAN.md`](docs/PLAN.md) — Original M0–M10 architecture & delivery plan
- [`docs/PLAN_V2.md`](docs/PLAN_V2.md) — Refinement & completion plan (R1–R8)
- [`docs/INTEGRATIONS.md`](docs/INTEGRATIONS.md) — Step-by-step setup for Gmail SMTP, Brevo SMTP, Twilio Verify, MSG91 (DLT), Razorpay, PAN, and Account Aggregator + troubleshooting
- [`docs/DATA_AUDIT.md`](docs/DATA_AUDIT.md) — Complete Screen → API → PostgreSQL table persistence audit
- [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) — Delivery summary, sandbox inventory, known limits, and next steps

---

## Troubleshooting

1. **Port 5432 already in use**: Update `POSTGRES_PORT`, `DATABASE_URL`, and `TEST_DATABASE_URL` in `.env` (`.env` is gitignored).
2. **`pg_trgm` extension missing**: Ensure your PostgreSQL user has extension privileges and run `CREATE EXTENSION IF NOT EXISTS pg_trgm;`.
3. **CORS or cookie refresh issues**: Ensure `FRONTEND_URL` and `CORS_ORIGINS` in `.env` match the exact origin (`http://localhost:5173`).
4. **Twilio trial error 21608**: On Twilio trial accounts, SMS can only be sent to phone numbers verified in the Twilio Console. See `docs/INTEGRATIONS.md`.
5. **MSG91 SMS not arriving in India**: MSG91 requires DLT Principal Entity + approved template ID registration (`MSG91_TEMPLATE_ID`). See `docs/INTEGRATIONS.md`.
6. **Tests failing on test database**: Create the separate test database specified by `TEST_DATABASE_URL` (default `idea2proof_test`).
