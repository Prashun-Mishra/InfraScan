from app.schemas.base import CamelModel


class NotificationResponse(CamelModel):
    id: str
    category: str
    title: str
    description: str
    timestamp: str
    is_read: bool
    severity: str
    link_to: str | None = None