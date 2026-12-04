from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.notification import NotificationRecord
from app.models.user import User
from app.schemas.notification import NotificationResponse

router = APIRouter()


def require_user(current_user: User | None) -> User:
    if current_user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return current_user


@router.get("", response_model=list[NotificationResponse])
def get_notifications(
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    user = require_user(current_user)
    return (
        db.query(NotificationRecord)
        .filter(NotificationRecord.user_id == user.id)
        .order_by(NotificationRecord.timestamp.desc())
        .all()
    )


@router.post("/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: str,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    user = require_user(current_user)
    notification = (
        db.query(NotificationRecord)
        .filter(
            NotificationRecord.id == notification_id,
            NotificationRecord.user_id == user.id,
        )
        .first()
    )
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    notification.is_read = True
    db.commit()
    db.refresh(notification)
    return notification


@router.post("/read-all", response_model=list[NotificationResponse])
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    user = require_user(current_user)
    db.query(NotificationRecord).filter(
        NotificationRecord.user_id == user.id,
        NotificationRecord.is_read.is_(False),
    ).update({NotificationRecord.is_read: True}, synchronize_session=False)
    db.commit()
    return (
        db.query(NotificationRecord)
        .filter(NotificationRecord.user_id == user.id)
        .order_by(NotificationRecord.timestamp.desc())
        .all()
    )