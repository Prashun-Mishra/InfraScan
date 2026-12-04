from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.user_preference import UserPreference
from app.schemas.user_preference import UserPreferencePayload, UserPreferenceResponse

router = APIRouter()


def require_user(current_user: User | None) -> User:
    if current_user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return current_user


@router.get("/me", response_model=UserPreferenceResponse)
def get_preferences(
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    user = require_user(current_user)
    saved = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    return {"preferences": saved.preferences if saved else {}}


@router.put("/me", response_model=UserPreferenceResponse)
def save_preferences(
    payload: UserPreferencePayload,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    user = require_user(current_user)
    saved = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if saved is None:
        saved = UserPreference(user_id=user.id, preferences=payload.preferences)
        db.add(saved)
    else:
        saved.preferences = payload.preferences
    db.commit()
    db.refresh(saved)
    return {"preferences": saved.preferences}