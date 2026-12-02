# Idea2Proof — Integrations Guide

Every external integration lives behind an adapter in `backend/app/integrations/` and is configured via `.env`. Whenever a local/sandbox fallback is active, the UI displays an explicit **Sandbox** or **Test mode** badge.

---

## 1. Real Email OTP via SMTP (`app/integrations/email.py`)

| Variable | Default | Description |
| --- | --- | --- |
| `EMAIL_MODE` | `smtp` | `smtp` (recommended) or `console` |
| `SMTP_HOST` | _(empty -> local Mailpit)_ | SMTP server hostname (e.g. `smtp.gmail.com` or `smtp-relay.brevo.com`) |
| `SMTP_PORT` | `587` | `587` for STARTTLS, `1025` for local Mailpit |
| `SMTP_USER` | _(empty)_ | SMTP login username |
| `SMTP_PASSWORD` | _(empty)_ | SMTP password or App Password |
| `SMTP_FROM` | `no-reply@idea2proof.local` | Verified sender email address |
| `SMTP_STARTTLS` | `true` | `true` for Gmail/Brevo/SES; `false` for Mailpit |

> When `SMTP_HOST` is left empty (or points to `localhost`/`mailpit`), emails are caught locally by Mailpit (`http://localhost:8025` in Docker Compose) or logged in dev mode, and the OTP screen shows **"Test mode: email caught locally"**. When a real SMTP host is configured, failures are surfaced honestly and never faked as success.

### Option A: Gmail App Password Setup
1. Enable **2-Step Verification** on your Google Account.
2. Go to **Google Account → Security → App passwords** and create a 16-character app password for "Idea2Proof".
3. Add to `.env`:
   ```env
   EMAIL_MODE=smtp
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_USER=youraddress@gmail.com
   SMTP_PASSWORD=xxxx xxxx xxxx xxxx
   SMTP_FROM=youraddress@gmail.com
   SMTP_STARTTLS=true
   ```
4. Test immediately:
   ```bash
   make test-email TO=youraddress@gmail.com
   ```

### Option B: Brevo (formerly Sendinblue) SMTP Setup
1. Create a free Brevo account and verify your sender email address.
2. Go to **SMTP & API → SMTP** and copy your SMTP login and master password / SMTP key.
3. Add to `.env`:
   ```env
   EMAIL_MODE=smtp
   SMTP_HOST=smtp-relay.brevo.com
   SMTP_PORT=587
   SMTP_USER=your-brevo-login@smtp-brevo.com
   SMTP_PASSWORD=xsmtpsib-...
   SMTP_FROM=verified-sender@yourdomain.com
   SMTP_STARTTLS=true
   ```
4. Test with `make test-email TO=you@example.com`.

---

## 2. Real Phone OTP via SMS (`app/integrations/sms.py`)

Indian phone numbers (`9876543210`, `09876543210`, `919876543210`, `+91 98765-43210`) are automatically normalised and validated to **E.164** (`+919876543210`). OTPs are **never logged** when `SMS_MODE` is not `console`.

| Variable | Default | Description |
| --- | --- | --- |
| `SMS_MODE` | `console` | `console` (dev only), `twilio_verify`, or `msg91` |
| `TWILIO_ACCOUNT_SID` | _(empty)_ | Twilio Account SID (`AC...`) |
| `TWILIO_AUTH_TOKEN` | _(empty)_ | Twilio Auth Token |
| `TWILIO_VERIFY_SERVICE_SID` | _(empty)_ | Twilio Verify Service SID (`VA...`) |
| `MSG91_AUTH_KEY` | _(empty)_ | MSG91 Auth Key |
| `MSG91_TEMPLATE_ID` | _(empty)_ | DLT-approved MSG91 OTP Template ID |

### Option A: Twilio Verify Setup
1. Create a Twilio account and open **Verify → Services → Create new**.
2. Copy the **Service SID (`VA...`)**, plus your **Account SID** and **Auth Token** from the Console dashboard.
3. Add to `.env`:
   ```env
   SMS_MODE=twilio_verify
   TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   TWILIO_VERIFY_SERVICE_SID=VAxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```
4. **Twilio Trial Limit**: On a free Twilio trial, SMS can **only be delivered to Verified Caller IDs** added in **Twilio Console → Phone Numbers → Verified Caller IDs**. Sending to an unverified number returns Twilio error `21608` and Idea2Proof displays a clear trial-limit message.
5. In `twilio_verify` mode, Twilio generates and validates the code via `VerificationCheck`, while Idea2Proof still enforces cooldown, hourly send caps, expiry, and max attempts.
6. Test with:
   ```bash
   make test-sms TO=+919876543210
   ```

### Option B: MSG91 OTP API Setup (India)
1. **TRAI DLT Requirement**: To deliver transactional OTP SMS in India via MSG91, register your business entity, 6-character Header (Sender ID), and OTP template (with `##OTP##` variable) on a TRAI DLT portal (Jio TrueConnect, Airtel DLT, Vilpower, or BSNL), then import the approved Template ID into MSG91.
2. Copy your **MSG91 Auth Key** and **OTP Template ID**.
3. Add to `.env`:
   ```env
   SMS_MODE=msg91
   MSG91_AUTH_KEY=your_msg91_auth_key
   MSG91_TEMPLATE_ID=your_dlt_approved_template_id
   ```
4. In `msg91` mode, Idea2Proof generates the 6-digit OTP, stores it HMAC-SHA256 hashed in `otp_codes`, dispatches it through MSG91 v5 OTP API, and verifies it locally against the hashed record.
5. Test with `make test-sms TO=+919876543210`.

---

## 3. PAN Verification (`app/integrations/pan.py`)

- `PAN_MODE=format_only` (default sandbox): validates `[A-Z]{5}[0-9]{4}[A-Z]`, valid 4th holder character (`P, C, H, F, A, T, B, L, J, G`), matches name against profile, encrypts with Fernet (`FIELD_ENCRYPTION_KEY`), shows masked (`AB***1234*F`), and queues for Verifier review.
- `PAN_MODE=sandbox_api`: posts `{"pan", "name"}` to `PAN_API_URL` with `Authorization: Bearer <PAN_API_KEY>`.
- Idea2Proof **never uses Aadhaar**.

---

## 4. Payments (`app/integrations/payments.py`)

- `PAYMENT_MODE=mock` (default test sandbox): instant mock order + settlement + ReportLab PDF invoice.
- `PAYMENT_MODE=razorpay_test`: uses Razorpay Orders API (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`), server-side HMAC SHA256 verification of `order_id|payment_id`, and webhook verification (`X-Razorpay-Signature` with `RAZORPAY_WEBHOOK_SECRET`).

---

## 5. Funds Check / Account Aggregator (`app/integrations/funds.py`)

- `FUNDS_MODE=self_declared` (default): founder declares available capital ("Self declared").
- `FUNDS_MODE=aa_mock`: local simulated consent screen at `/mock-aa` ("Account Aggregator (Sandbox)").
- `FUNDS_MODE=aa_provider`: licensed RBI Account Aggregator adapter (`AA_PROVIDER_BASE_URL`, `AA_PROVIDER_CLIENT_ID`, `AA_PROVIDER_CLIENT_SECRET`, `AA_PROVIDER_API_KEY`). Raw bank statements are never stored.

---

## 6. Troubleshooting

| Symptom | Cause & Fix |
| --- | --- |
| `SMTPAuthenticationError (535)` with Gmail | Regular Gmail password was used instead of a 16-char **App Password**, or 2FA is off. |
| `Twilio trial account can only send SMS to verified phone numbers` | Add the destination `+91...` number in Twilio Console → Verified Caller IDs, or upgrade Twilio. |
| MSG91 returns `Invalid template` or SMS not received in India | Confirm your DLT Entity ID, Header, and OTP template are approved and mapped in MSG91. |
| Startup log shows `[CONFIG WARNING]` | Real `SMTP_HOST` or `SMS_MODE` is selected, but one or more required credentials in `.env` are blank. |
| Emails appear as `"Test mode: email caught locally"` | `SMTP_HOST` is empty or `localhost`/`mailpit`. Configure a real SMTP host to deliver to external inboxes. |
