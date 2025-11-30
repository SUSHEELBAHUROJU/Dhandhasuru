from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional, List
from core.logging_config import get_logger
from .models import Notification

logger = get_logger(__name__)


class NotificationsService:
    """
    Notifications Service
    
    MOCK IMPLEMENTATION for SMS/Email/Push notifications.
    
    To replace with real providers:
    1. Implement adapters in /adapters/notifications/
    2. Replace mock methods with actual API calls (Twilio, SendGrid, FCM, etc.)
    """
    
    @staticmethod
    def send_notification(
        db: Session,
        user_id: int,
        notification_type: str,
        message: str,
        channel: str = "email",
        subject: str = None,
        extra_data: dict = None
    ) -> Notification:
        """Send a notification (mock)."""
        notification = Notification(
            user_id=user_id,
            notification_type=notification_type,
            channel=channel,
            subject=subject,
            message=message,
            extra_data=extra_data,
            status="sent",
            sent_at=datetime.utcnow(),
            delivered_at=datetime.utcnow()
        )
        db.add(notification)
        db.commit()
        db.refresh(notification)
        
        logger.info(f"Notification sent: {notification.id} to user {user_id} via {channel}")
        return notification
    
    @staticmethod
    def send_bulk_notification(
        db: Session,
        user_ids: List[int],
        notification_type: str,
        message: str,
        channel: str = "email",
        subject: str = None,
        extra_data: dict = None
    ) -> List[Notification]:
        """Send notifications to multiple users."""
        notifications = []
        for user_id in user_ids:
            notif = NotificationsService.send_notification(
                db, user_id, notification_type, message, channel, subject, extra_data
            )
            notifications.append(notif)
        return notifications
    
    @staticmethod
    def send_invoice_reminder(db: Session, user_id: int, invoice_number: str, amount: float, due_date: datetime) -> Notification:
        """Send invoice due reminder."""
        message = f"Reminder: Invoice {invoice_number} for ₹{amount:.2f} is due on {due_date.strftime('%d %b %Y')}. Please make payment to avoid late fees."
        return NotificationsService.send_notification(
            db, user_id, "invoice_reminder", message, "sms",
            extra_data={"invoice_number": invoice_number, "amount": amount}
        )
    
    @staticmethod
    def send_kyc_status(db: Session, user_id: int, status: str, reason: str = None) -> Notification:
        """Send KYC status notification."""
        if status == "approved":
            message = "Great news! Your KYC verification is complete. You can now access credit facilities."
        else:
            message = f"Your KYC verification was not successful. Reason: {reason or 'Please contact support.'}"
        
        return NotificationsService.send_notification(
            db, user_id, "kyc_status", message, "email",
            subject=f"KYC Verification {status.title()}"
        )
    
    @staticmethod
    def send_credit_approved(db: Session, user_id: int, limit: float) -> Notification:
        """Send credit limit approved notification."""
        message = f"Congratulations! Your credit limit of ₹{limit:.2f} has been approved. Start using platform credit for your purchases."
        return NotificationsService.send_notification(
            db, user_id, "credit_approved", message, "email",
            subject="Credit Limit Approved"
        )
    
    @staticmethod
    def get_user_notifications(db: Session, user_id: int, skip: int = 0, limit: int = 50) -> List[Notification]:
        """Get notifications for a user."""
        return db.query(Notification).filter(
            Notification.user_id == user_id
        ).order_by(Notification.created_at.desc()).offset(skip).limit(limit).all()
    
    @staticmethod
    def mark_as_read(db: Session, notification_id: int, user_id: int) -> Notification:
        """Mark notification as read."""
        notification = db.query(Notification).filter(
            Notification.id == notification_id,
            Notification.user_id == user_id
        ).first()
        if not notification:
            raise ValueError("Notification not found")
        
        notification.read_at = datetime.utcnow()
        db.commit()
        db.refresh(notification)
        return notification
    
    @staticmethod
    def get_unread_count(db: Session, user_id: int) -> int:
        """Get unread notification count."""
        return db.query(Notification).filter(
            Notification.user_id == user_id,
            Notification.read_at == None
        ).count()
