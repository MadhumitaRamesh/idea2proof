# Idea2Proof — Integrations Guide

Every external integration sits behind an adapter interface in `backend/app/integrations/` and is controlled via environment variables in `.env`. Whenever a sandbox or fallback mode is active, the UI displays a visible **Sandbox** or **Test mode** badge.

---

## 1. Email (`app/integrations/email.py`)

| Variable | Default | Options / Notes |
| --- | --- | --- |
| `EMAIL_MODE` | `smtp` | `smtp` or `console` |
| `SMTP_HOST` | `localhost` | Set to `mailpit` in Docker Compose (UI at `http://localhost:8025`) |
| `SMTP_PORT` | `1025` | `1025` for Mailpit, `587` for production SMTP |
| `SMTP_USERNAME` | _(empty)_ | SMTP username for production relay |
| `SMTP_PASSWORD` | _(empty)_ | SMTP password / app key |
| `SMTP_USE_TLS` | `false` | Set `true` for STARTTLS |
| `EMAIL_FROM` | `no-reply@idea2proof.local` | Sender address |

**How to switch to live SMTP**: Set `EMAIL_MODE=smtp`, `SMTP_HOST`, `SMTP_PORT=587`, `SMTP_USE_TLS=true`, `SMTP_USERNAME`, and `SMTP_PASSWORD`.

---

## 2. Phone OTP (`app/integrations/sms.py`)

| Variable | Default | Notes |
| --- | --- | --- |
| `SMS_MODE` | `console` | `console` (dev only — logs OTP in stdout & returns `dev_otp` in non-prod) or `twilio_verify` |
| `TWILIO_ACCOUNT_SID` | _(empty)_ | Twilio Account SID |
| `TWILIO_AUTH_TOKEN` | _(empty)_ | Twilio Auth Token |
| `TWILIO_VERIFY_SERVICE_SID` | _(empty)_ | Twilio Verify Service SID (`VA...`) |

**How to switch to Twilio Verify**: Create a Twilio Verify Service, set `SMS_MODE=twilio_verify` and populate the three `TWILIO_*` variables. In `ENV=production`, OTP codes are never logged or returned in responses.

---

## 3. PAN Verification (`app/integrations/pan.py`)

| Variable | Default | Notes |
| --- | --- | --- |
| `PAN_MODE` | `format_only` | `format_only` (local regex + holder-type + name match + admin review) or `sandbox_api` |
| `PAN_API_URL` | _(empty)_ | HTTP POST endpoint accepting `{"pan", "name"}` |
| `PAN_API_KEY` | _(empty)_ | Bearer token for the PAN verification provider |

> Note: Idea2Proof **never** uses Aadhaar. PAN is encrypted at rest using Fernet (`FIELD_ENCRYPTION_KEY`) and displayed masked (`AB***1234*F`).

---

## 4. Payments (`app/integrations/payments.py`)

| Variable | Default | Notes |
| --- | --- | --- |
| `PAYMENT_MODE` | `mock` | `mock` (instant local sandbox) or `razorpay_test` |
| `RAZORPAY_KEY_ID` | _(empty)_ | Razorpay Test Key ID (`rzp_test_...`) |
| `RAZORPAY_KEY_SECRET` | _(empty)_ | Razorpay Test Key Secret (used for Orders API + HMAC SHA256 signature verification) |
| `RAZORPAY_WEBHOOK_SECRET` | _(empty)_ | Secret configured on Razorpay webhook (`X-Razorpay-Signature`) |

**How to switch to `razorpay_test`**:
1. Create a Razorpay Test account and generate test API keys.
2. Set `PAYMENT_MODE=razorpay_test`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and `RAZORPAY_WEBHOOK_SECRET`.
3. Configure the webhook URL `https://<your-host>/api/v1/payments/webhook/razorpay` for `payment.captured`.

---

## 5. Funds Check & Account Aggregator (`app/integrations/funds.py`)

| Variable | Default | Notes |
| --- | --- | --- |
| `FUNDS_MODE` | `self_declared` | `self_declared`, `aa_mock` (`/mock-aa`), or `aa_provider` |
| `AA_PROVIDER_BASE_URL` | _(empty)_ | Licensed RBI Account Aggregator / TSP base URL |
| `AA_PROVIDER_CLIENT_ID` | _(empty)_ | FIU client ID |
| `AA_PROVIDER_CLIENT_SECRET` | _(empty)_ | FIU client secret |
| `AA_PROVIDER_API_KEY` | _(empty)_ | Bearer API key |

> Privacy guarantee: Idea2Proof never stores raw bank statements or account numbers. Only the computed available balance, funding gap, mode, consent ID, and timestamp are saved.

---

## 6. PDF Generation (`app/services/pdf.py`)

Uses local **ReportLab** — no external API keys required. Generates:
- Sequential GST/Tax Invoices (`I2P-YYYY-00001`)
- Founder Pitch Packs (with plain-English Demand Score explanation)
- Voter Contribution Certificates (unlocked at 25 quality responses)
