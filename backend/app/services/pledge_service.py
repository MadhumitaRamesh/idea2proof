from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Idea, Pledge, User
from app.services.notifications import send_notification
from app.services.rewards import issue_founder_offer_codes


def resolve_pledges_on_close(db: Session, idea: Idea) -> dict:
    pledges = (
        db.execute(
            select(Pledge)
            .where(Pledge.idea_id == idea.id, Pledge.status == "pledged")
            .with_for_update()
        )
        .scalars()
        .all()
    )
    goal = idea.test_plan.pledge_goal if idea.test_plan else 15
    goal_met = len(pledges) >= goal
    new_status = "charge_pending" if goal_met else "released"
    now = datetime.now(UTC)

    for pl in pledges:
        pl.status = new_status
        pl.status_updated_at = now
        u = db.get(User, pl.user_id)
        if u:
            if goal_met:
                send_notification(
                    db,
                    user=u,
                    event_type="pledge_goal_met",
                    title=f"Pledge goal met for '{idea.title}'!",
                    body=(
                        f"Voting has closed and the pledge goal was reached. Your promise to buy "
                        f"{pl.quantity} unit(s) is now charge_pending. Note: no real money is moved in this build."
                    ),
                    link_url="/rewards",
                )
            else:
                send_notification(
                    db,
                    user=u,
                    event_type="pledge_released",
                    title=f"Pledge released for '{idea.title}'",
                    body="The voting window ended without meeting the pledge goal, so your promise to buy has been released.",
                    link_url="/rewards",
                )

    offers_issued = issue_founder_offer_codes(db, idea)
    return {
        "pledges_updated": len(pledges),
        "goal_met": goal_met,
        "new_status": new_status,
        "offers_issued": offers_issued,
    }
