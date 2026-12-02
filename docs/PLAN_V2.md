# Idea2Proof — Refinement & Completion Plan (V2: R1–R8)

> **Branch**: `release/v1`
> **Note**: `docs/BUILD_SPEC.md` was not present in the repo; this plan audits every section of the original Idea2Proof product specification and `docs/PLAN.md`.

---

## Feature Completeness Audit (Pre-Refinement Baseline)

| Spec Area | Status Before R1–R8 | Action in R1–R8 |
| --- | --- | --- |
| Real HTML Email OTP via SMTP (`SMTP_USER`, `SMTP_STARTTLS`, Mailpit fallback badge) | Partial (`SMTP_USERNAME`/`SMTP_USE_TLS`, plain text) | **R1**: Align env names, HTML template, Mailpit/local fallback label, `make test-email` |
| Real Phone OTP (`console`, `twilio_verify` check API, `msg91` OTP API, E.164 `+91` norm) | Partial (no `msg91`, no Twilio VerificationCheck, no E.164 norm) | **R1**: Full provider interface + E.164 validation + `make test-sms` + startup warnings + HTTP-mocked tests |
| OTP UI (countdown, resend cooldown, masked contact, helpful errors) | Partial (no countdown / masked contact) | **R1**: Upgrade `VerifyOtpPage.jsx` |
| Separate `/admin/login` with email + password + email OTP 2FA | Missing | **R2**: Add `/admin/login`, admin OTP 2FA flow, `make create-admin`, bootstrap admin env, friendly Not Allowed page |
| Strict Admin Role Isolation (Verifier vs Moderator vs Super Admin) | Done (verify & add dedicated tests) | **R2**: Hide unauthorized UI items, add dedicated role-isolation API + UI tests |
| Flagship Food & Beverage demo founder at Gate 5 (Funds) with 140+ votes, Go verdict, partial compliance (1 approved, 1 pending, 1 reupload_requested) | Partial (cosmetics idea was at `funding`, not F&B at Gate 5 with 140+ votes and 3 doc states) | **R3**: Upgrade seeder with flagship F&B founder + `make reset-demo` |
| Semantic Dark Mode Tokens + 3-way Theme Toggle (Light / Dark / System, no flash) + Playwright `axe-core` WCAG AA contrast check | Partial (2-way toggle, some hardcoded colors, no axe-core test) | **R4**: Full semantic CSS tokens, pre-paint script in `index.html`, 3-way toggle, Recharts dark styling, axe-core contrast test + dark screenshots |
| Bulletproof Auth (single-flight 401 refresh interceptor, cross-tab logout via `BroadcastChannel`/`storage`, TanStack Query cache clear, return-to URL, desktop/mobile avatar menu) | Partial (no Axios 401 refresh interceptor, no cross-tab logout, unauth `Sign out` on `/explore`) | **R5**: Full Axios single-flight refresh, cross-tab logout, avatar menu, return-to redirect, auth tests |
| 100% Database-Backed Audit + `docs/DATA_AUDIT.md` | Partial (hardcoded `INDIAN_CITIES`/static category select on Partner page) | **R6**: Replace hardcoded lists with API data where appropriate, write `docs/DATA_AUDIT.md`, add persistence tests |
| Leftovers & Responsive Polish (375/768/1024/1440, 404/error pages, nav spacing, touch swipe) | Partial (tight navbar at 817px, no 404 page, unauth shell nav) | **R7**: Dedicated 404 page, responsive polish, error boundary, full audit |
| Quality Gate, Clean Reset Test, Secret Scan, Screenshots, Push `release/v1` | Pending | **R8**: Run all tests/lint/Playwright/build, update README & `docs/FINAL_REPORT.md`, push `release/v1` |

---

## Milestones R1 to R8

### R1 — Real Email and Phone OTP ✅
- [x] Upgrade `app/core/config.py` to support `SMTP_USER` (alias `SMTP_USERNAME`), `SMTP_STARTTLS` (alias `SMTP_USE_TLS`), `SMTP_FROM` (alias `EMAIL_FROM`), `SMS_MODE` (`console` | `twilio_verify` | `msg91`), `MSG91_AUTH_KEY`, `MSG91_TEMPLATE_ID`.
- [x] Upgrade `app/integrations/email.py`: multipart plain + clean editorial HTML email with OTP, 5-minute expiry, and "If you did not request this, ignore this email." Mailpit/local fallback only when SMTP host/credentials are unconfigured, returning `sandbox: True` + `"Test mode: email caught locally"`.
- [x] Upgrade `app/integrations/sms.py`: normalize & validate Indian numbers to E.164 (`+91XXXXXXXXXX`); implement `console`, `twilio_verify` (send + server-side `/VerificationCheck`), and `msg91` (send via MSG91 OTP API, verified against our hashed `otp_codes` table). Clear error messages for invalid numbers, provider failures, and Twilio trial unverified numbers. Never log OTPs/tokens when `SMS_MODE != console`.
- [x] Startup config check in `app/main.py` lifespan logging clear warnings when real SMTP/SMS modes are selected with missing credentials.
- [x] CLI test scripts (`python -m app.cli test-email`, `python -m app.cli test-sms`) wired to `make test-email TO=...` and `make test-sms TO=...`.
- [x] Upgrade `VerifyOtpPage.jsx`: live 5-min expiry countdown, 30s resend cooldown button, masked email/phone display, explicit `"Test mode: email caught locally"` / sandbox badges.
- [x] Update `.env.example`, `docs/INTEGRATIONS.md` (Gmail App Password, Brevo SMTP, Twilio Verify + trial limit, MSG91 + DLT requirement, troubleshooting), and add HTTP-mocked integration tests (`tests/test_otp_providers.py`).

### R2 — Admin Login and Access ✅
- [x] Separate admin sign-in page at `/admin/login` with matching design system: Step 1 email + password (`/api/v1/auth/admin/login`), Step 2 mandatory email OTP verification (`/api/v1/auth/admin/verify-otp`). Admin accounts skip PAN and plan checks.
- [x] CLI command `make create-admin EMAIL=... NAME=... ROLE=super_admin|verifier|moderator` prompting securely with `getpass` (never in shell history).
- [x] First-run bootstrap admin from `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` (only when no admin exists; blocked in production unless `ALLOW_BOOTSTRAP_ADMIN_IN_PROD=true`).
- [x] Strict role isolation for Verifier, Moderator, Super Admin (API + UI menus) + friendly "Not allowed" page for logged-in non-admins opening `/admin/*`.
- [x] Add comprehensive RBAC & admin 2FA tests (`tests/test_admin_auth_rbac.py`).

### R3 — Demo Founder with Flagship Food & Beverage Idea at Gate 5 (Funds) ✅
- [x] Flagship founder (`founder1@idea2proof.dev` / `FounderProof123`) owns a realistic Food & Beverage idea (*Nilgiri Single-Estate Spiced Cold Brew Concentrate*) with 148 verified voter responses, realistic comments, price answers, pledges exceeding the goal, Demand Score > 75 with High confidence and Go verdict, full Van Westendorp Price Lab, saved 5,000-run Risk Simulation, and completed Financial Plan.
- [x] Idea state is `funds_check` (Gate 5): Gates 1–4 complete (PAN verified, idea approved, Go verdict, financial plan complete), compliance checklist partially ticked, with 3 documents in distinct states: 1 `approved`, 1 `pending`, and 1 `reupload_requested` with a verifier reason.
- [x] Keep 6 other ideas across stages (draft, live low, live strong, funding/partner-ready, closed Tweak, closed Stop). All marked `is_demo=True` with UI badge.
- [x] Add `make reset-demo` (`python -m app.seed --reset-demo`) to wipe and reseed demo rows only without touching non-demo data.

### R4 — Dark Mode Fix Across Every Page ✅
- [x] Full semantic RGB CSS token system (`--bg`, `--surface`, `--surface-2`, `--text`, `--text-muted`, `--border`, `--accent`, `--accent-contrast`, `--success`, `--warning`, `--danger`, `--night-*`) in light & dark mode; removed every hardcoded colour across all components, forms, placeholders, dropdowns, tables, modals, toasts, Recharts charts, badges, skeletons, landing, auth, app shell, admin console, and 404/error pages.
- [x] 3-option theme selector (`Light` / `Dark` / `System`) persisted in `localStorage` and applied via an inline `<script>` in `index.html` before first paint (zero FOUC).
- [x] Installed `@axe-core/playwright`, added Playwright contrast audit (`e2e/theme_contrast.spec.js`) visiting all routes in light & dark mode with zero WCAG AA contrast violations, and visually inspected dark mode screenshots.

### R5 — Authentication and Sessions Everywhere ✅
- [x] Single-flight Axios 401 refresh interceptor (queued retries with one shared refresh promise, clean logout on failure).
- [x] Logout revokes refresh token server-side, clears cookies, clears `queryClient.clear()`, clears local auth state, broadcasts logout across tabs via `BroadcastChannel` + `storage` event, and redirects to `/login` (or `/admin/login` for admins).
- [x] Protected routes preserve intended destination (`state.from`) and redirect back after login; default role redirects (founder -> `/founder`, voter -> `/explore`, partner -> `/partner`, admin -> `/admin`).
- [x] Clean desktop & mobile avatar/account menu with Sign Out (and Sign In / Sign Up when unauthenticated — never showing Sign Out when logged out).
- [x] Added unit (`src/__tests__/AuthSession.test.jsx`) & Playwright E2E (`e2e/auth_sessions.spec.js`) tests.

### R6 — Everything from the Database ✅
- [x] Audited every frontend & backend file for hardcoded lists, fake numbers, `setTimeout` fakes, or `localStorage` data storage; replaced static partner category dropdown & scheme state filter with database-backed API responses.
- [x] Wrote `docs/DATA_AUDIT.md` mapping every screen to its PostgreSQL table(s) and API endpoint(s).
- [x] Added full round-trip persistence integration test (`tests/test_persistence_audit.py`) and verified clean Alembic migration from scratch (`downgrade base && upgrade head`).

### R7 — Finish Every Leftover Part ✅
- [x] Dedicated `NotFoundPage` (404) & React `ErrorBoundary`.
- [x] Responsive navbar spacing (`lg:flex`), mobile touch swipe gestures on Explore Swipe Deck, and Playwright verification of zero overflow/console/network errors across 375, 768, 1024, and 1440px widths plus flagship Gate 5 click-through (`e2e/responsive_and_flagship.spec.js`).
- [x] Verified clear Sandbox / Test mode / Demo data badges across all fallback features.

### R8 — Quality Gate and Push to GitHub ✅
- [x] Run `ruff`, `eslint`, `prettier`, `pytest`, `vitest`, all Playwright E2E specs, and `vite build`.
- [x] Embed light & dark mode screenshots from `docs/screenshots/` in `README.md`.
- [x] Scan tree and git history to confirm zero secrets and `.env` ignored.
- [x] Update `README.md` and `docs/FINAL_REPORT.md`.
- [x] Push branch `release/v1` to `origin`, open/describe PR into `main`, and report commit hash + R1–R8 pass/fail summary.
