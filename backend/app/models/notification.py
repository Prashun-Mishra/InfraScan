from sqlalchemy import Boolean, Column, String, Text
from app.db.session import Base


class NotificationRecord(Base):
    __tablename__ = "notifications"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, nullable=False, index=True)
    category = Column(String, nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False, default="")
    timestamp = Column(String, nullable=False)
    is_read = Column(Boolean, nullable=False, default=False)
    severity = Column(String, nullable=False, default="Info")
    link_to = Column(String, nullable=True)