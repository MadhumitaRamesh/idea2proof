# Idea2Proof

Prove demand before you build it.

Idea2Proof is a pre launch demand validation and startup funding guidance web application built for product founders in India, especially small food, craft, and consumer product businesses.

## What Idea2Proof Does

Founders can test a product idea with real buyers before spending money on bulk inventory or manufacturing.

1. A founder signs up, verifies email and phone OTP, verifies identity with PAN, and activates a founder plan.
2. The founder creates a product idea with 1 to 3 variants, uploads photos, sets a vote goal and pledge goal, and submits it for moderation.
3. Public voters browse ideas in a grid or swipe deck, compare variants, vote, leave feedback, answer four pricing questions, and optionally make a non binding promise to buy 1 to 5 units.
4. The platform computes a Demand Score from 0 to 100 with a 90 percent confidence range, a best price range using Van Westendorp analysis, a 5,000 run profit risk simulation, a financial break even plan, and a Go, Tweak, or Stop verdict with plain reasons.
5. On a Go verdict, the founder sees the Indian licences and registrations required for that product category, uploads compliance documents for verifier review, checks available funds, matches with 22 official Indian government schemes, reads a step by step bank loan guide, downloads a Pitch Pack PDF, and receives opt in introductions from approved venture capital firms and incubators.

## Core Business Rules

1. Idea2Proof never holds investor money and never sells company shares. It only facilitates opt in introductions after the founder accepts.
2. Idea2Proof never collects, stores, or asks for Aadhaar in any form.
3. A voter pledge is a non binding promise to buy. No real money moves for pledges in this build.
4. Founder subscription payments use a payment gateway in test mode by default.
5. OTP codes are never displayed on screen in the web app.

## User Roles

| Role | Cost | Main Capabilities |
| --- | --- | --- |
| Founder | Paid monthly plan | Create ideas with 1 to 3 variants, view Demand Score, Price Lab, Risk Simulation, Financial Estimator, Compliance Guide, Documents, Funds Check, Government Schemes, Pitch PDF, and Partner Introductions |
| Voter | Free | Explore and swipe ideas, vote, answer price questions, make non binding pledges, earn points, badges, launch offers, and a PDF Contribution Certificate |
| Partner (VC or Incubator) | Free (Admin approved) | Filter anonymous funding ready startup teasers and request opt in introductions |
| Super Admin | Internal | Full platform analytics, founder verification, moderation, document review, partner approval, fraud flags, audit logs, and settings |
| Verifier | Internal | Founder PAN verification and compliance document review only |
| Moderator | Internal | Idea moderation and fraud review only |

## Screenshots

| Landing Page (Light Mode) | Landing Page (Dark Mode) |
| --- | --- |
| ![Landing Light](docs/screenshots/landing-light.png) | ![Landing Dark](docs/screenshots/landing-dark.png) |

| Flagship Results and Score Lab (Dark Mode) | Compliance and Documents (Dark Mode) |
| --- | --- |
| ![Results Dark](docs/screenshots/results-dark.png) | ![Compliance Dark](docs/screenshots/compliance-dark.png) |

| Funding Hub and Schemes (Dark Mode) | Admin Console (Dark Mode) |
| --- | --- |
| ![Funding Dark](docs/screenshots/funding-dark.png) | ![Admin Dark](docs/screenshots/admin-dark.png) |

## Tech Stack

### Frontend
JavaScript (no TypeScript), React 18, Vite, React Router, Tailwind CSS, Recharts, Framer Motion, React Hook Form with Zod, TanStack Query, Axios, Vitest, React Testing Library, Playwright with axe core accessibility checks, ESLint, and Prettier.

### Backend
Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, PostgreSQL 16 with the pg_trgm extension, argon2 cffi, PyJWT, slowapi, NumPy, ReportLab, VADER Sentiment, httpx, cryptography, Pillow, Ruff, and pytest.

### Infrastructure and Tooling
Docker Compose (PostgreSQL 16, Mailpit local email catcher, FastAPI backend, Vite frontend), Makefile, and GitHub Actions CI.

## Repository Structure

```text
frontend/                  React 18 JavaScript application, Tailwind theme tokens, Vitest and Playwright tests
backend/                   FastAPI application, 44 normalized PostgreSQL tables, Alembic migrations, services, seed, pytest suite
docs/                      Plans, integration setup guide, database audit, final report, and screenshots
docker-compose.yml         Local multi container setup (postgres, mailpit, backend, frontend)
Makefile                   Setup, migrate, seed, reset, lint, test, admin creation, and email/SMS test commands
.env.example               Safe template for all environment variables (never commit .env)
.github/workflows/ci.yml   Automated lint, test, and build workflow
```

## Quick Start

### Option 1: Docker Compose

```bash
git clone https://github.com/MadhumitaRamesh/idea2proof.git
cd idea2proof
cp .env.example .env
make setup
make dev
make migrate
make seed
```

### Option 2: Local Python 3.12, Node, and PostgreSQL

1. Make sure PostgreSQL is running and has the `pg_trgm` extension available.
2. Copy `.env.example` to `.env` and set `DATABASE_URL` and `TEST_DATABASE_URL` to match your local PostgreSQL instance.
3. Run the setup, migration, seed, and dev server commands:

```bash
cp .env.example .env
make setup
make migrate
make seed
make dev
```

### Local URLs

1. Web App: `http://localhost:5173`
2. Admin Login Page: `http://localhost:5173/admin/login`
3. Backend API Docs: `http://localhost:8000/docs`
4. Mailpit Local Inbox (when using Docker): `http://localhost:8025`

## How to Log In as Admin

Admin accounts have their own sign in page and use two step verification (email and password first, then a 6 digit email OTP). Admin accounts skip founder PAN and subscription plan checks.

1. Open `http://localhost:5173/admin/login` in your browser.
2. Enter one of the admin emails and passwords listed in the Demo Logins table below and click Continue.
3. Read the 6 digit OTP from your email inbox. If you have not configured real SMTP yet, read it in Mailpit (`http://localhost:8025` with Docker) or in the backend server terminal log.
4. Enter the 6 digit OTP and click Verify and Open Console.

### Creating Your Own Admin Account

Run the secure CLI command below. It asks for the password privately so it never appears in your terminal history:

```bash
make create-admin EMAIL=you@yourdomain.com NAME="Your Name" ROLE=super_admin
```

Valid roles are `super_admin`, `verifier`, and `moderator`. You can also configure a first run bootstrap admin using `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD` in `.env` (only runs when no admin exists in the database).

## Demo Logins (Development Only)

These seeded accounts are strictly for local development and testing. Never use them in production. Change all secrets and create fresh admin accounts before deploying publicly.

| Role | Sign In Page | Email | Password | Notes |
| --- | --- | --- | --- | --- |
| Super Admin | `/admin/login` | `admin@idea2proof.dev` | `AdminProof123` | Full admin console access |
| Verifier | `/admin/login` | `verifier@idea2proof.dev` | `VerifierProof123` | Founder PAN and document verification only |
| Moderator | `/admin/login` | `moderator@idea2proof.dev` | `ModeratorProof123` | Idea moderation and fraud flags only |
| Flagship Founder (Gate 5 Funds) | `/login` | `founder1@idea2proof.dev` | `FounderProof123` | Owns Nilgiri Single Estate Spiced Cold Brew Concentrate (Food and Beverage, 148 votes, Go verdict, Score above 75, Price Lab, Risk Sim, Financial Plan, 1 approved doc, 1 pending doc, 1 reupload requested doc, ready for Funds Check and Schemes) |
| Second Founder | `/login` | `founder2@idea2proof.dev` | `FounderProof123` | Owns additional ideas across live and funding stages |
| Community Voter | `/login` | `voter001@idea2proof.dev` | `VoterProof123` | Browse, swipe, vote, pledge, and view rewards |
| Partner (VC) | `/login` | `partner1@idea2proof.dev` | `PartnerProof123` | Kaveri Seed Ventures, anonymous deal flow and introductions |
| Partner (Incubator) | `/login` | `partner2@idea2proof.dev` | `PartnerProof123` | Madras Craft Incubator, anonymous deal flow and introductions |

Run `make seed` anytime (safe to run multiple times), or `make reset-demo` to reset only demo rows while keeping your real accounts intact.

## How to Receive Real Email and Mobile OTP

By default, `.env.example` runs in local test mode so the app works immediately without API keys. Because OTP codes are never shown on screen, configure real SMTP and SMS keys in your local `.env` file to receive OTP codes in your real inbox and on your mobile phone.

### 1. Real Email OTP (Gmail App Password or Brevo SMTP)

Add these values to your `.env` file and restart the backend server:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=youraddress@gmail.com
SMTP_PASSWORD=your_16_char_gmail_app_password
SMTP_FROM=youraddress@gmail.com
SMTP_STARTTLS=true
```

For Gmail, enable 2 Step Verification in your Google Account, create an App Password under Security, and paste that 16 character password into `SMTP_PASSWORD` (do not use your regular Gmail login password).

Test real email delivery directly from the terminal:

```bash
make test-email TO=youraddress@gmail.com
```

### 2. Real Mobile SMS OTP (Twilio Verify or MSG91)

Option A: Twilio Verify

```env
SMS_MODE=twilio_verify
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_twilio_auth_token
TWILIO_VERIFY_SERVICE_SID=VAxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

Note: On a Twilio free trial account, SMS can only be delivered to phone numbers you have verified inside the Twilio Console.

Option B: MSG91 (India)

```env
SMS_MODE=msg91
MSG91_AUTH_KEY=your_msg91_auth_key
MSG91_TEMPLATE_ID=your_dlt_approved_template_id
```

Note: Sending SMS in India with MSG91 requires DLT Principal Entity registration and an approved OTP template ID.

Test real SMS delivery directly from the terminal:

```bash
make test-sms TO=+919876543210
```

Indian mobile numbers are automatically normalized to E.164 format (`+91XXXXXXXXXX`). Full step by step setup instructions and error fixes are in [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md).

## What Is Real vs Test Mode

| Feature | Default Local Mode | Real Production Mode |
| --- | --- | --- |
| PostgreSQL Database (44 tables, triggers, views, pg_trgm search) | Real | Real |
| Authentication (Argon2id, JWT, rotating httpOnly refresh cookies, cross tab logout, RBAC, Fernet PAN encryption) | Real | Real |
| Analytics (Demand Score, 90 percent bootstrap CI, VADER sentiment, Van Westendorp Price Lab, 5,000 run Risk Simulator) | Real | Real |
| PDF Generation (Invoices, Pitch Packs, Contribution Certificates via ReportLab) | Real | Real |
| 22 Official Indian Government Schemes and Category Compliance Rules | Real | Real |
| Email OTP | Test mode (Mailpit or backend console log) | Real SMTP via `.env` |
| Mobile SMS OTP | Test mode (`SMS_MODE=console`) | Real Twilio Verify or MSG91 via `.env` |
| PAN Check | Sandbox (`format_only` with Verifier review) | External API adapter (`PAN_MODE=sandbox_api`) |
| Founder Subscription Payments | Test mode (`mock`) | Razorpay Test or Live (`PAYMENT_MODE=razorpay_test`) |
| Account Aggregator Funds Check | Sandbox (`self_declared` or `/mock-aa`) | RBI licensed AA provider (`FUNDS_MODE=aa_provider`) |

## Makefile Commands

| Command | Purpose |
| --- | --- |
| `make setup` | Creates `.env`, Python 3.12 virtual environment, and installs backend and frontend packages |
| `make migrate` | Runs Alembic migrations up to the latest schema |
| `make seed` | Seeds demo data idempotently (safe to run twice) |
| `make reset-demo` | Deletes and reseeds only demo data without touching real accounts |
| `make create-admin EMAIL=... NAME=... ROLE=...` | Creates or promotes an admin account with a hidden password prompt |
| `make test-email TO=you@example.com` | Sends a real test OTP email and prints success or the exact SMTP error |
| `make test-sms TO=+91XXXXXXXXXX` | Sends a real test OTP SMS and prints success or the exact provider error |
| `make dev` | Starts PostgreSQL, Mailpit, FastAPI, and Vite |
| `make lint` | Runs Ruff, ESLint, and Prettier checks |
| `make test` | Runs backend pytest and frontend Vitest suites |
| `make reset` | Downgrades, re migrates, and re seeds the database from scratch |

## Documentation

1. [docs/PLAN.md](docs/PLAN.md): Original M0 to M10 engineering plan
2. [docs/PLAN_V2.md](docs/PLAN_V2.md): Refinement and completion checklist (R1 to R8)
3. [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md): Detailed setup guide for Gmail SMTP, Brevo, Twilio Verify, MSG91, Razorpay, PAN, and Account Aggregator
4. [docs/DATA_AUDIT.md](docs/DATA_AUDIT.md): Full map of every screen to its API endpoints and PostgreSQL tables
5. [docs/FINAL_REPORT.md](docs/FINAL_REPORT.md): Delivery summary, sandbox inventory, and next steps

## Troubleshooting

1. Not receiving email or mobile OTP: Make sure you updated `.env` (not `.env.example`) with real SMTP and SMS credentials and restarted the backend server. Run `make test-email` and `make test-sms` to see the exact provider response.
2. Port 5432 already in use: Change `POSTGRES_PORT`, `DATABASE_URL`, and `TEST_DATABASE_URL` in `.env`.
3. Missing `pg_trgm` extension: Run `CREATE EXTENSION IF NOT EXISTS pg_trgm;` in PostgreSQL.
4. Twilio error 21608: Verify the destination mobile number inside your Twilio trial console before testing.
5. MSG91 SMS blocked in India: Confirm your DLT Entity ID, Sender ID, and approved OTP Template ID are active in MSG91.
6. Refresh cookie or CORS errors: Confirm `FRONTEND_URL` and `CORS_ORIGINS` in `.env` match the exact browser origin (`http://localhost:5173`).
