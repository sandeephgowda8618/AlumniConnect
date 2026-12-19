"""AlumniConnect Pydantic Schemas for In-App Notifications"""

from app.core.clock import UtcDatetime
from typing import Optional
from pydantic import ConfigDict, BaseModel


class NotificationOut(BaseModel):
    notification_id: int
    recipient_user_id: int
    title: str
    body: str
    created_at: UtcDatetime
    read_at: Optional[UtcDatetime] = None
    is_read: bool = False

    model_config = ConfigDict(from_attributes=True)
