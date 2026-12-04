from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.notification import NotificationRecord


def create_notification(
    db: Session,
    user_id: str | None,
    category: str,
    title: str,
    description: str,
    severity: str,
    link_to: str,
) -> None:
    if user_id:
        db.add(
            NotificationRecord(
                id=f"NOTIF-{uuid4().hex}",
                user_id=user_id,
                category=category,
                title=title,
                description=description,
                timestamp=datetime.now(timezone.utc).isoformat(),
                is_read=False,
                severity=severity,
                link_to=link_to,
            )
        )