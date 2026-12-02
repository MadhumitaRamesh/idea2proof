# Idea2Proof — Pre-Launch Demand Validation & Startup Funding Guidance (India)

**Prove it before you build it.**

Idea2Proof helps Indian food, craft, and consumer product founders validate real buyer demand before investing in inventory. Founders upload 1 to 3 product variants, collect verified votes, Van Westendorp pricing answers, and non-binding pledges, receive a 0–100 Demand Score with a Go / Tweak / Stop verdict, run a 5,000-run Monte Carlo profit simulation, follow category compliance checklists, match 22+ Indian government schemes, generate a Pitch Pack PDF, and accept opt-in VC or incubator introductions.

> **Business Rules**
> - Idea2Proof **never holds investor money** and **never sells equity shares**. It makes introductions only.
> - Idea2Proof **never collects or uses Aadhaar**.
> - Voter pledges are **non-binding promises to buy**; no real money moves for pledges in this build.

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
- **FastAPI OpenAPI Docs**: `http://localhost:8000/docs`
- **Mailpit Inbox (Docker)**: `http://localhost:8025`

---

## Demo Account Logins (Development Only)

> **Warning**: These seeded accounts are strictly for local development and testing. Never use them in production.

| Role | Email | Password |
| --- | --- | --- |
| **Super Admin** | `admin@idea2proof.dev` | `AdminProof123` |
| **Verifier** | `verifier@idea2proof.dev` | `VerifierProof123` |
| **Moderator** | `moderator@idea2proof.dev` | `ModeratorProof123` |
| **Founder (Go + Partner Ready)** | `founder1@idea2proof.dev` | `FounderProof123` |
| **Founder (Live Strong Idea)** | `founder2@idea2proof.dev` | `FounderProof123` |
| **Voter (Community)** | `voter001@idea2proof.dev` | `VoterProof123` |
| **Partner (VC — Kaveri Seed)** | `partner1@idea2proof.dev` | `PartnerProof123` |
| **Partner (Incubator — Madras Craft)** | `partner2@idea2proof.dev` | `PartnerProof123` |

Run `make seed` anytime (it is idempotent and safe to run twice).

---

## What Is Real vs. Sandbox Mode

| Capability | Mode in Default Dev Build | How to Switch |
| --- | --- | --- |
| PostgreSQL 16 + `pg_trgm`, Triggers, Views, Row Locks | **Real** | Always real |
| Argon2id, JWT + Rotating httpOnly Refresh Cookies, RBAC, Fernet PAN Encryption | **Real** | Always real |
| Demand Score, Bootstrap 90% CI, VADER Sentiment, Van Westendorp Price Lab, NumPy 5,000-Run Risk Simulator | **Real** | Always real |
| ReportLab PDFs (Invoices, Pitch Packs, Certificates) | **Real** | Always real |
| 22 Official Indian Govt Schemes & Category Compliance Guide | **Real** (researched official URLs; unverified state-specific items clearly tagged) | Admin editable |
| Email / Phone OTP | **Sandbox** (`console` / Mailpit) | See `docs/INTEGRATIONS.md` |
| PAN Verification | **Sandbox** (`format_only` + Verifier review) | `PAN_MODE=sandbox_api` |
| Founder Subscription Payments | **Sandbox / Test Mode** (`mock`) | `PAYMENT_MODE=razorpay_test` |
| Account Aggregator Funds Check | **Sandbox** (`self_declared` or `/mock-aa`) | `FUNDS_MODE=aa_provider` |

---

## Commands (`Makefile`)

- `make setup` — Creates `.env`, Python 3.12 venv, installs backend & frontend dependencies.
- `make migrate` — Runs Alembic database migrations (`alembic upgrade head`).
- `make seed` — Runs idempotent demo seed (`python -m app.seed`: 310 users, 6 ideas across stages, 300+ responses).
- `make dev` — Starts Docker Compose (or local uvicorn + Vite fallback).
- `make lint` — Runs `ruff check`, `ruff format --check`, `eslint`, and `prettier --check`.
- `make test` — Runs `pytest` (backend) and `vitest` (frontend).
- `make reset` — Downgrades, re-migrates, and re-seeds the database cleanly.

---

## Troubleshooting

1. **Port 5432 already in use**: Update `POSTGRES_PORT`, `DATABASE_URL`, and `TEST_DATABASE_URL` in `.env` (`.env` is gitignored).
2. **`pg_trgm` extension missing**: Ensure your PostgreSQL user has extension privileges and run `CREATE EXTENSION IF NOT EXISTS pg_trgm;`.
3. **CORS or cookie refresh issues**: Ensure `FRONTEND_URL` and `CORS_ORIGINS` in `.env` match the exact origin (`http://localhost:5173`).
4. **Tests failing on test database**: Create the separate test database specified by `TEST_DATABASE_URL` (default `idea2proof_test`).
