# Idea2Proof — Database Persistence & Data Source Audit

Every real screen in Idea2Proof loads and persists its state through FastAPI `/api/v1` endpoints backed by **PostgreSQL 16** (44 normalized tables managed by Alembic migrations). Zero business records are stored in `localStorage` or mocked with `setTimeout`.

## Screen → API → PostgreSQL Table Map

| Route / Screen | Frontend Page | API Endpoints | Primary PostgreSQL Tables |
| --- | --- | --- | --- |
| `/` (Landing) | `LandingPage.jsx` | `GET /api/v1/admin/public-stats`, `GET /api/v1/plans` | `ideas`, `responses`, `pledges`, `partners`, `plans` |
| `/signup` | `SignupPage.jsx` | `POST /api/v1/auth/signup` | `users`, `founder_profiles`, `partners`, `otp_codes`, `refresh_tokens`, `devices`, `audit_logs` |
| `/verify-otp` | `VerifyOtpPage.jsx` | `POST /api/v1/otp/send`, `POST /api/v1/otp/verify` | `otp_codes`, `users`, `audit_logs` |
| `/login` | `LoginPage.jsx` | `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout` | `users`, `refresh_tokens`, `devices`, `fraud_flags`, `audit_logs` |
| `/admin/login` | `AdminLoginPage.jsx` | `POST /api/v1/auth/admin/login`, `POST /api/v1/auth/admin/verify-otp`, `POST /api/v1/auth/admin/resend-otp` | `users`, `otp_codes`, `refresh_tokens`, `audit_logs` |
| `/forgot-password` | `ForgotPasswordPage.jsx` | `POST /api/v1/auth/forgot-password`, `POST /api/v1/auth/reset-password` | `users`, `otp_codes`, `refresh_tokens`, `audit_logs` |
| `/settings` | `SettingsPage.jsx` | `GET /api/v1/users/me`, `PATCH /api/v1/users/me/profile`, `PATCH /api/v1/users/me/notifications-settings`, `PATCH /api/v1/users/me/privacy`, `POST /api/v1/founders/pan`, `GET /api/v1/users/me/export`, `DELETE /api/v1/users/me` | `users`, `founder_profiles`, `notification_preferences`, `privacy_settings`, `audit_logs` |
| `/billing` | `BillingPage.jsx` | `GET /api/v1/plans`, `GET /api/v1/payments/subscription`, `GET /api/v1/payments/history`, `POST /api/v1/payments/checkout`, `POST /api/v1/payments/verify`, `GET /api/v1/payments/{id}/invoice` | `plans`, `subscriptions`, `payments`, `invoices`, `audit_logs` |
| `/founder` | `FounderDashboardPage.jsx` | `GET /api/v1/founders/gates`, `GET /api/v1/ideas/mine`, `POST /api/v1/ideas/{id}/submit`, `POST /api/v1/ideas/{id}/extend`, `POST /api/v1/ideas/{id}/close` | `founder_profiles`, `ideas`, `idea_variants`, `test_plans`, `score_snapshots`, `financial_plans`, `fund_checks`, `compliance_progress`, `documents`, `audit_logs` |
| `/founder/ideas/new` | `IdeaWizardPage.jsx` | `GET /api/v1/ideas/categories`, `POST /api/v1/ideas`, `POST /api/v1/ideas/{id}/media`, `POST /api/v1/ideas/{id}/submit` | `categories`, `ideas`, `idea_variants`, `idea_media`, `test_plans`, `audit_logs` |
| `/founder/ideas/:id/results` | `ResultsPage.jsx` | `GET /api/v1/results/{id}`, `POST /api/v1/results/{id}/recompute`, `GET/PUT /api/v1/financials/{id}`, `GET /api/v1/financials/benchmarks/{slug}`, `POST /api/v1/results/{id}/simulate` | `score_snapshots`, `responses`, `pledges`, `idea_variants`, `financial_plans`, `category_benchmarks`, `simulations` |
| `/founder/ideas/:id/compliance` | `CompliancePage.jsx` | `GET /api/v1/compliance/ideas/{id}`, `PUT /api/v1/compliance/ideas/{id}/rules/{rule_id}`, `GET/POST /api/v1/documents/{id}`, `GET /api/v1/documents/{id}/file/{doc_id}` | `compliance_rules`, `compliance_progress`, `documents`, `audit_logs` |
| `/founder/ideas/:id/funding` | `FundingHubPage.jsx` | `GET /api/v1/funds/ideas/{id}`, `POST /api/v1/funds/ideas/{id}/check`, `GET /api/v1/schemes`, `POST /api/v1/schemes/{sid}/save`, `GET /api/v1/schemes/bank-loan-guide`, `POST/GET /api/v1/pitch/{id}` | `fund_checks`, `financial_plans`, `schemes`, `saved_schemes`, `pitch_packs`, `documents`, `score_snapshots` |
| `/mock-aa` | `MockAaPage.jsx` | `POST /api/v1/funds/ideas/{id}/check` (`mode=aa_mock`) | `fund_checks`, `audit_logs` |
| `/founder/ideas/:id/intros` | `FounderIntrosPage.jsx` | `GET /api/v1/introductions/founder`, `POST /api/v1/introductions/{id}/respond` | `introductions`, `partner_profiles`, `notifications`, `audit_logs` |
| `/explore` | `ExplorePage.jsx` | `GET /api/v1/ideas/categories`, `GET /api/v1/explore`, `POST /api/v1/explore/{id}/save`, `POST /api/v1/explore/{id}/share` | `categories`, `ideas`, `idea_variants`, `idea_media`, `saved_ideas`, `referral_shares` |
| `/ideas/:id` | `IdeaDetailPage.jsx` | `GET /api/v1/ideas/{id}`, `POST /api/v1/responses`, `GET /api/v1/pledges/mine`, `POST /api/v1/pledges/{id}/cancel`, `POST /api/v1/explore/{id}/save`, `POST /api/v1/explore/{id}/share` | `ideas`, `idea_variants`, `idea_media`, `responses`, `pledges`, `reward_ledger`, `user_badges`, `score_snapshots`, `fraud_flags` |
| `/rewards` | `RewardsPage.jsx` | `GET /api/v1/rewards/dashboard`, `POST /api/v1/rewards/perks/{id}/redeem`, `GET /api/v1/rewards/certificate/pdf` | `reward_ledger`, `user_badges`, `badges`, `reward_claims`, `users` |
| `/notifications` | `NotificationsPage.jsx` | `GET /api/v1/notifications`, `POST /api/v1/notifications/{id}/read`, `POST /api/v1/notifications/read-all` | `notifications` |
| `/partner` | `PartnerDashboardPage.jsx` | `GET /api/v1/partners/profile`, `GET /api/v1/ideas/categories`, `GET /api/v1/partners/teasers`, `GET/POST /api/v1/introductions`, `PATCH /api/v1/introductions/{id}/status` | `partner_profiles`, `categories`, `ideas`, `score_snapshots`, `financial_plans`, `introductions`, `notifications`, `audit_logs` |
| `/admin/*` | `AdminConsolePage.jsx` | `GET /api/v1/admin/analytics`, `GET/POST /api/v1/admin/founders`, `GET/POST /api/v1/moderation/queue`, `GET/POST /api/v1/admin/documents`, `GET/POST /api/v1/admin/partners`, `GET/POST /api/v1/admin/fraud-flags`, `GET /api/v1/admin/audit-logs`, `GET/PUT /api/v1/admin/settings` | `users`, `founder_profiles`, `ideas`, `moderation_reviews`, `documents`, `partner_profiles`, `fraud_flags`, `audit_logs`, `platform_settings` |

## Intentional Browser-Only Storage Keys

No business records or application content are persisted in browser storage. Only five lightweight client/session keys are used:

1. `localStorage.i2p_theme` — Theme preference (`light` | `dark` | `system`), read before first paint in `index.html`.
2. `localStorage.i2p_access_token` — Short-lived JWT access token paired with the HttpOnly refresh cookie (`i2p_refresh_token`).
3. `localStorage.i2p_device_id` — Anonymous browser device identifier sent via `X-Device-Id` for anti-fraud multi-account detection.
4. `localStorage.i2p_logout_event` — Timestamp key written on logout to synchronize cross-tab sign-out alongside `BroadcastChannel('i2p_auth')`.
5. `sessionStorage.i2p_pending_otp` — Ephemeral development/sandbox OTP metadata (masked target and sandbox banner label) cleared immediately after verification or sign-out.
