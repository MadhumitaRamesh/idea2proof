"""allow_admin_login_otp_purpose

Revision ID: a7c1d84e9f21
Revises: c4d930faa95d
Create Date: 2026-12-02 23:42:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a7c1d84e9f21"
down_revision: str | None = "c4d930faa95d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_otp_purpose", "otp_codes", type_="check")
    op.create_check_constraint(
        "ck_otp_purpose",
        "otp_codes",
        "purpose IN ('verify_email','verify_phone','reset_password','admin_login')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_otp_purpose", "otp_codes", type_="check")
    op.create_check_constraint(
        "ck_otp_purpose",
        "otp_codes",
        "purpose IN ('verify_email','verify_phone','reset_password')",
    )
