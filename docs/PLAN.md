# Idea2Proof — Engineering Plan & Milestone Tracker

> **Product**: Pre-launch demand validation and startup funding guidance platform for Indian product founders (food, craft, consumer products).
> **Repository**: `https://github.com/MadhumitaRamesh/idea2proof.git`
> **Stack**: React 18 (JS, Vite, Tailwind, Recharts, Framer Motion, RHF+Zod, TanStack Query, Axios) + FastAPI (Python 3.12, SQLAlchemy 2, Alembic, Pydantic v2, PostgreSQL 16 + `pg_trgm`, Argon2id, PyJWT, slowapi, numpy, ReportLab, vaderSentiment, cryptography, Pillow).

---

## Architecture Overview

- **Monorepo Layout**:
  - `/frontend` — React 18 SPA (JavaScript only, no TypeScript), Tailwind CSS with editorial sand/clay/night design tokens, light/dark mode, PWA manifest + service worker.
  - `/backend` — FastAPI modular architecture (`app/core`, `app/db`, `app/api/v1`, `app/services`, `app/integrations`, `app/schemas`, `app/seed`, `tests`).
  - `/docs` — `PLAN.md`, `INTEGRATIONS.md`, `FINAL_REPORT.md`, and screenshots for README.
  - `/docker-compose.yml`, `/Makefile`, `/.github/workflows/ci.yml`, `/.env.example`, `/.gitignore`, `/README.md`.
- **Database**: PostgreSQL with `pg_trgm`, ~40+ normalized tables, CHECK constraints, partial & trigram indexes, PL/pgSQL triggers (`updated_at`, audit log, live-idea response guard), views (public leaderboard, partner teasers, admin analytics), and `SELECT FOR UPDATE` row locks on pledges and payments.
- **API Contract**: Versioned at `/api/v1`, OpenAPI at `/docs`, unified error envelope `{"error": {"code": "...", "message": "...", "fields": {}}}`, paginated lists, server-enforced RBAC dependencies.
- **Integrations (Adapter Pattern + Sandbox Labels)**:
  - Email: SMTP (Mailpit in dev / local console fallback if SMTP unavailable).
  - Phone OTP: `console` (dev) | `twilio_verify`.
  - PAN: `format_only` (default) | `sandbox_api`.
  - Payments: `mock` (default) | `razorpay_test` (HMAC SHA256 signature + webhook verification + idempotency).
  - Funds Check: `self_declared` (default) | `aa_mock` (`/mock-aa`) | `aa_provider`.
  - PDF: ReportLab (invoices, pitch packs, contribution certificates).

---

## Milestones

### M0 — Repository scaffold, Docker Compose, CI, linting, environment files, health route
- Monorepo folder structure (`/backend`, `/frontend`, `/docs`, `/.github/workflows`).
- Backend FastAPI app with structured config (`pydantic-settings`), error envelope handlers, security headers middleware, CORS, `/api/v1/health` (DB + version check), ruff config, pytest scaffold.
- Frontend Vite + React 18 (JS) + Tailwind CSS + design tokens (Instrument Serif, Manrope, sand/surface/ink/clay/cocoa/dusk/night/status colors, light/dark mode toggle) + ESLint + Prettier + Vitest + Playwright config.
- `docker-compose.yml` (postgres 16, backend, frontend, mailpit), `Makefile` (`setup`, `dev`, `test`, `lint`, `seed`, `reset`), `.env.example`, `.gitignore`, `.github/workflows/ci.yml`.
- **Verify**: Start backend & frontend, hit `/api/v1/health`, run lint & tests, commit & push.

### M1 — Database models, first migration, auth, OTP, roles and permissions, profiles
- Full normalized SQLAlchemy 2 schema (~42 tables) + Alembic initial migration with `pg_trgm`, triggers (`updated_at`, audit log, response-on-live-idea guard), views (leaderboard, partner teasers, admin analytics), and partial/trigram indexes.
- Argon2id password hashing, JWT access tokens (15 min) + rotating revocable `httpOnly` SameSite refresh cookies, rate limiting (`slowapi`), Fernet encryption at rest for PAN.
- Signup (Founder/Voter/Partner), dual Email + Phone OTP (6 digits, hashed, 5 min expiry, max 5 attempts, 30s cooldown, max 5/hr), login, logout, refresh, forgot password by OTP, change password.
- Founder profile: PAN validation (`[A-Z]{5}[0-9]{4}[A-Z]`, valid 4th char, name matching, masked display, encrypted storage, PAN card upload for review) + GSTIN format & checksum validation.
- Profile, notification preferences (daily cap), privacy settings.
- Reusable RBAC FastAPI dependencies + comprehensive unit/integration tests (including broken access control and SQLi test).
- Frontend Auth flows (Signup with strength meter, OTP verification, Login, Forgot Password, Profile & PAN/GSTIN settings, App Shell with left rail / top bar / mobile bottom nav).

### M2 — Plans, payments, subscriptions, invoices
- Plans CRUD (seeded Basic ₹199/mo, Pro ₹499/mo, optional free trial flag off by default).
- Payment adapter (`mock` and `razorpay_test` with HMAC SHA256 signature verification, webhook with `X-Razorpay-Signature`, idempotency keys, `SELECT FOR UPDATE`).
- 30-day subscriptions, expiry checks blocking idea publication when expired, reminder jobs (5 days before & on expiry), admin mock refunds.
- Sequential PDF invoices via ReportLab.
- Frontend Billing & Plans page with sandbox/test mode indicator, checkout flow, subscription status, invoice PDF download.

### M3 — Idea wizard, media, quality checker, moderation, lifecycle
- Multi-step Idea Wizard: title, category, problem, solution, target audience (age bands & cities), price, 1–3 variants, 1–6 images (jpg/png/webp, <=5MB, magic-byte/Pillow verification, random filenames), optional video link, test plan (vote goal, pledge goal, 7/14/30d duration, reward offer), visibility controls.
- Quality checker (hard errors vs soft warnings).
- Proof of submission: UTC timestamp + SHA-256 content hash.
- Moderation: `pg_trgm` similarity copy-check, prohibited words list, approve / reject with reason / request changes.
- Enforced state machine (service layer + DB CHECK constraint): `draft`, `submitted`, `changes_requested`, `rejected`, `live`, `closed`, `verdict_ready`, `compliance`, `documents_review`, `funds_check`, `funding`, `launched`, `archived`.
- Voting window controls: early close only after day 7, single extension up to +7 days.
- Frontend Founder Dashboard with 6-Gate Journey Tracker, Idea Wizard, Idea Management.

### M4 — Explore feed, responses, pledges, rewards, fraud checks
- Explore page: touch/keyboard swipe deck (like/pass/save) + grid view, filters (category, city, price, trending), text search.
- Idea detail page: public info, head-to-head variant selector, response form (editable 24h, buy intent, 1–5 rating, variant, 500-char comment, 4 Van Westendorp price questions, optional 1–5 unit pledge with clear "You are promising to buy. You are not paying now." disclaimer).
- Pledge lifecycle (`pledged`, `charge_pending`, `charged_test`, `cancelled`, `released`) with `SELECT FOR UPDATE`, automatic resolution on close.
- Save, share with referral code tracking.
- Append-only Rewards ledger (+10 quality comment >=15 words, +5 response, +20 pledge, +5 verified referral, +50 Spotted Early on Go, daily cap 100, spam=0), Levels (Taster 0, Insider 200, Trendsetter 1000), milestone badges, top supporter offer codes, perk catalogue redemption, ReportLab PDF contribution certificate after 25 quality responses.
- Fraud rules: device ID + UA hash, multi-account on device, >5 responses per device/network in 10 min, unusual bursts; flagged responses get weight 0; admin freeze/clear.
- Rules enforced: 1 response per verified voter per idea, no own-idea response, live-only (service + DB trigger), 30 responses/day cap.

### M5 — Scoring, price lab, risk simulator, financial estimator, verdict, results screens
- All weights & thresholds read from `settings` table.
- Demand Score (0–100), trust weights (1.0–1.5, 0 if flagged), `n_eff`, 5 components (interest 30%, pledge 30%, VADER sentiment 15%, price_accept 15%, engagement 10%), confidence (Low/Medium/High), seeded 300-resample bootstrap 90% CI.
- Verdict (Go / Tweak / Stop / Not enough data yet) with top 3 strongest & 3 weakest reasons + rule-based suggestions.
- Variant winner (>=10pt lead & `n_eff >= 30`).
- Van Westendorp Price Discovery Lab (PMC, OPP, IPP, PME via linear interpolation, best range PMC–PME).
- Vectorized NumPy Risk Simulator (5000 seeded runs, Beta + Triangular, editable assumptions, safe batch size <=15% loss risk).
- Financial Estimator with `cost_benchmarks` ("Sample estimate, replace with real quotes"), break-even, 20% safety buffer, payback time.
- Comment Themes: top 5 bigrams (stop words removed) with count & avg sentiment + disabled-by-default summarizer interface.
- Score snapshots recomputed on every response, pledge, or admin change.
- Frontend Results Dashboard (Recharts charts, interactive simulator, financial planner).

### M6 — Compliance guide, document upload and verification
- Research-verified compliance rules table by category (FSSAI, GST, Udyam, Legal Metrology, Trademark, Cosmetics CDSCO, Electronics BIS/CRS, Apparel, Craft/GI, etc.) with official URLs, costs/times, renewal cycles, source URLs, and last verified dates (unverified marked explicitly).
- Founder interactive checklist + secure document uploads (PDF/JPG/PNG <=5MB, random filename, authenticated download endpoint only).
- Verifier review workflow (approve, reject with reason, request re-upload).

### M7 — Funds check, scheme finder, loan guide, pitch PDF, funding readiness
- Funds Check (`self_declared`, `aa_mock` with `/mock-aa` consent flow + Sandbox label, `aa_provider` adapter; never stores raw bank data). Funding gap calculation.
- Government Scheme Finder: >=20 verified Indian central & state schemes (Startup India, MUDRA, CGTMSE, Stand-Up India, PMEGP, PMFME, SFURTI, MyScheme, TANSEED, NEEDS, UYEGP, etc.) with eligibility filters, saved schemes, and "Apply on the official site" / "Verify before applying" notices.
- Step-by-step Bank Loan Guide with document checklist and official links.
- Pitch Pack PDF (ReportLab) covering problem, solution, audience, Demand Score & plain-English methodology, price lab, risk summary, financials, funding need, compliance status.
- Funding Readiness Score (0–100: identity 20, idea approved 10, demand 30, financial plan 20, documents 15, no fraud flags 5; >=75 + all gates for partner visibility).

### M8 — Partners, introductions, notifications
- Partner onboarding (org name, VC/incubator type, website) + admin approval.
- Partner dashboard with anonymous teasers & filters (category, min score, ticket size, city).
- Introduction workflow (`requested`, `accepted`, `declined`, `meeting`, `closed`), max 500 char message, contact reveal strictly post-acceptance.
- In-app + email notifications with daily user cap across all lifecycle events.

### M9 — Admin console, analytics, audit log, seed data, demo tools
- Admin queues: founder/PAN verification, idea moderation (with `pg_trgm` similarity alerts), document review, partner approval, fraud flags & account freeze.
- Management CRUD: compliance rules, schemes, plans, reward settings, perks, platform settings (weights/thresholds), cost benchmarks.
- Analytics dashboard (users, active ideas, verdict split, gate funnel conversion, revenue, responses, fraud counts).
- Filterable audit log with CSV export.
- Repeatable idempotent `make seed` (`python -m app.seed`): 1 Super Admin, 1 Verifier, 1 Moderator, 2 approved partners, 5 active founders, ~300 voters, 6 realistic ideas across stages (draft, live low, live strong, closed Go, closed Tweak, closed Stop), marked `is_demo=True` with UI "Demo data" badge.
- Non-production Demo Tools: fast-forward voting window, inject synthetic response batch, reset demo data.

### M10 — Landing page and design polish, PWA, accessibility and performance checks, documentation, final QA
- Editorial cinematic landing page (all 8 sections, Instrument Serif + Manrope, grain SVG `feTurbulence` + layered gradients, animated Demand Score dial in dark night section, live API metrics, plans from API, honest FAQ, legal footer).
- PWA manifest + service worker for app shell caching.
- Responsive & accessibility QA across 375px, 768px, 1024px, 1440px (zero console/network errors).
- Full Playwright E2E test covering the end-to-end golden path + screenshots for `README.md`.
- Complete `docs/INTEGRATIONS.md`, `README.md`, and `docs/FINAL_REPORT.md`.

---

## Execution Log & Notes

- **Environment Note**: Local macOS host uses Homebrew PostgreSQL (Docker not installed locally); `docker-compose.yml` is built and validated for PostgreSQL 16 + Mailpit + backend + frontend, while local development & test execution runs directly against local PostgreSQL + Python 3.12 virtualenv + Vite.
