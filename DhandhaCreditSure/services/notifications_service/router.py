from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from core.database import get_db
from core.security import get_current_user, require_role, RoleChecker
from services.auth_service.models import User
from .schemas import NotificationCreate, NotificationResponse, NotificationSend
from .service import NotificationsService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.post("/send", response_model=List[NotificationResponse], status_code=status.HTTP_201_CREATED)
async def send_notifications(
    data: NotificationSend,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Send notifications to users (admin only)."""
    notifications = NotificationsService.send_bulk_notification(
        db,
        data.user_ids,
        data.notification_type,
        data.message,
        data.channel,
        data.subject,
        data.extra_data
    )
    return notifications


@router.get("/me", response_model=List[NotificationResponse])
async def get_my_notifications(
    skip: int = 0,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current user's notifications."""
    notifications = NotificationsService.get_user_notifications(
        db, current_user.id, skip=skip, limit=limit
    )
    return notifications


@router.get("/me/unread-count")
async def get_unread_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get unread notification count."""
    count = NotificationsService.get_unread_count(db, current_user.id)
    return {"unread_count": count}


@router.post("/{notification_id}/read", response_model=NotificationResponse)
async def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Mark notification as read."""
    try:
        notification = NotificationsService.mark_as_read(db, notification_id, current_user.id)
        return notification
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
