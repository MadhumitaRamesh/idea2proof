from datetime import UTC, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.models import Notification, User
from app.integrations.email import send_email


def send_notification(
    db: Session,
    *,
    user: User,
    event_type: str,
    title: str,
    body: str,
    link_url: str | None = None,
    bypass_cap: bool = False,
) -> Notification | None:
    if not bypass_cap:
        since = datetime.now(UTC) - timedelta(hours=24)
        sent_today = (
            db.query(func.count(Notification.id))
            .filter(Notification.user_id == user.id, Notification.created_at >= since)
            .scalar()
            or 0
        )
        if sent_today >= user.notification_daily_cap:
            return None

    channels = []
    if user.in_app_notifications:
        channels.append("in_app")
    if user.email_notifications:
        channels.append("email")
    if not channels:
        return None

    channel = "both" if len(channels) == 2 else channels[0]
    notif = Notification(
        user_id=user.id,
        event_type=event_type,
        title=title[:180],
        body=body,
        link_url=link_url,
        channel=channel,
    )
    db.add(notif)

    if user.email_notifications:
        send_email(to_email=user.email, subject=f"[Idea2Proof] {title}", body=body)

    return notif
