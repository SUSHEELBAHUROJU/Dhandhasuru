from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime


class NotificationCreate(BaseModel):
    user_id: int
    notification_type: str
    channel: str = "email"
    subject: Optional[str] = None
    message: str
    extra_data: Optional[Dict[str, Any]] = None


class NotificationResponse(BaseModel):
    id: int
    user_id: int
    notification_type: str
    channel: str
    subject: Optional[str] = None
    message: str
    status: str
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    read_at: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class NotificationSend(BaseModel):
    user_ids: List[int]
    notification_type: str
    channel: str = "email"
    subject: Optional[str] = None
    message: str
    extra_data: Optional[Dict[str, Any]] = None
