import argparse
import getpass
import sys

from app.core.config import get_settings
from app.core.security import check_password_strength, hash_password
from app.db.models import User
from app.db.session import SessionLocal
from app.integrations.email import build_otp_email_html, send_email
from app.integrations.sms import normalize_indian_phone, send_sms_otp


def cmd_test_email(to_addr: str) -> int:
    settings = get_settings()
    code = "482910"
    res = send_email(
        to_email=to_addr,
        subject="Idea2Proof Test Email",
        body=(
            f"This is a test email from Idea2Proof.\n"
            f"Sample verification code: {code} (expires in 5 minutes).\n"
            "If you did not request this, you can safely ignore this email."
        ),
        html_body=build_otp_email_html(code, "SMTP Connectivity Test", 5),
    )
    if res.get("sent"):
        print(
            f"SUCCESS: Email sent to {to_addr} via mode={res.get('mode')} "
            f"(host={settings.smtp_host or 'localhost'}, sandbox={res.get('sandbox')})."
        )
        if res.get("sandbox_label"):
            print(f"NOTE: {res['sandbox_label']}")
        return 0
    print(f"FAILED: {res.get('error')}", file=sys.stderr)
    return 1


def cmd_test_sms(to_phone: str) -> int:
    normalized, err = normalize_indian_phone(to_phone)
    if err or not normalized:
        print(f"FAILED: {err}", file=sys.stderr)
        return 1
    res = send_sms_otp(phone=normalized, code="482910", purpose="cli_test")
    if res.get("sent"):
        print(
            f"SUCCESS: SMS dispatched to {normalized} via mode={res.get('mode')} "
            f"(sandbox={res.get('sandbox')})."
        )
        if res.get("sandbox_label"):
            print(f"NOTE: {res['sandbox_label']}")
        return 0
    print(f"FAILED: {res.get('error')}", file=sys.stderr)
    return 1


def cmd_create_admin(email: str, name: str, role: str) -> int:
    if role not in ("super_admin", "verifier", "moderator"):
        print(
            "FAILED: ROLE must be one of super_admin, verifier, or moderator.",
            file=sys.stderr,
        )
        return 1

    pw = getpass.getpass("Enter password for admin (min 10 chars, upper+lower+digit): ")
    pw2 = getpass.getpass("Confirm password: ")
    if pw != pw2:
        print("FAILED: Passwords do not match.", file=sys.stderr)
        return 1
    ok, err = check_password_strength(pw)
    if not ok:
        print(f"FAILED: {err}", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        clean_email = email.strip().lower()
        existing = db.query(User).filter(User.email == clean_email).first()
        if existing:
            existing.full_name = name.strip()
            existing.role = role
            existing.password_hash = hash_password(pw)
            existing.email_verified = True
            existing.phone_verified = True
            existing.is_active = True
            existing.is_frozen = False
            db.commit()
            print(f"SUCCESS: Updated & promoted existing user {clean_email} to role={role}.")
            return 0

        # Generate a unique synthetic admin phone placeholder if creating fresh
        count = db.query(User).count() + 1
        phone = f"+919899{count:06d}"
        user = User(
            email=clean_email,
            phone=phone,
            full_name=name.strip(),
            password_hash=hash_password(pw),
            role=role,
            email_verified=True,
            phone_verified=True,
            is_active=True,
            is_demo=False,
        )
        db.add(user)
        db.commit()
        print(f"SUCCESS: Created admin account {clean_email} with role={role}.")
        return 0
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    p_email = sub.add_parser("test-email")
    p_email.add_argument("--to", required=True)

    p_sms = sub.add_parser("test-sms")
    p_sms.add_argument("--to", required=True)

    p_adm = sub.add_parser("create-admin")
    p_adm.add_argument("--email", required=True)
    p_adm.add_argument("--name", required=True)
    p_adm.add_argument("--role", required=True)

    args = parser.parse_args()
    if args.command == "test-email":
        sys.exit(cmd_test_email(args.to))
    elif args.command == "test-sms":
        sys.exit(cmd_test_sms(args.to))
    elif args.command == "create-admin":
        sys.exit(cmd_create_admin(args.email, args.name, args.role))


if __name__ == "__main__":
    main()
