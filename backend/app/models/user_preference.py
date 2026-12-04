from sqlalchemy import Column, ForeignKey, JSON, String
from app.db.session import Base


class UserPreference(Base):
    __tablename__ = "user_preferences"

    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    preferences = Column(JSON, nullable=False, default=dict)