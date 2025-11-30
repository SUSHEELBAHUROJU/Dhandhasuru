from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta
from typing import Optional, List
import secrets
import hashlib
import random
import string
from core.security import get_password_hash, verify_password, create_access_token, create_refresh_token
from core.event_bus import event_bus, EventTopics
from core.logging_config import get_logger
from .models import User, Tenant, Invitation, OTPToken, AuditLog, RefreshToken, InvitationStatus, OTPPurpose
from .schemas import UserCreate, UserUpdate, TenantCreate, TenantUpdate, InvitationCreate

logger = get_logger(__name__)


class AuditService:
    """Service for comprehensive audit logging."""
    
    @staticmethod
    def log(
        db: Session,
        action: str,
        entity_type: str,
        entity_id: int = None,
        user_id: int = None,
        tenant_id: int = None,
        old_values: dict = None,
        new_values: dict = None,
        ip_address: str = None,
        user_agent: str = None,
        request_id: str = None,
        status: str = "success",
        error_message: str = None
    ) -> AuditLog:
        """Create an audit log entry."""
        audit_log = AuditLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            old_values=old_values,
            new_values=new_values,
            ip_address=ip_address,
            user_agent=user_agent,
            request_id=request_id,
            status=status,
            error_message=error_message
        )
        db.add(audit_log)
        db.commit()
        db.refresh(audit_log)
        return audit_log
    
    @staticmethod
    def get_logs(
        db: Session,
        tenant_id: int = None,
        user_id: int = None,
        action: str = None,
        entity_type: str = None,
        entity_id: int = None,
        start_date: datetime = None,
        end_date: datetime = None,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[AuditLog], int]:
        """Get audit logs with filtering."""
        query = db.query(AuditLog)
        
        if tenant_id:
            query = query.filter(AuditLog.tenant_id == tenant_id)
        if user_id:
            query = query.filter(AuditLog.user_id == user_id)
        if action:
            query = query.filter(AuditLog.action == action)
        if entity_type:
            query = query.filter(AuditLog.entity_type == entity_type)
        if entity_id:
            query = query.filter(AuditLog.entity_id == entity_id)
        if start_date:
            query = query.filter(AuditLog.created_at >= start_date)
        if end_date:
            query = query.filter(AuditLog.created_at <= end_date)
        
        total = query.count()
        logs = query.order_by(AuditLog.created_at.desc()).offset(skip).limit(limit).all()
        return logs, total


class TenantService:
    """Service for multi-tenant management."""
    
    @staticmethod
    def create_tenant(db: Session, tenant_data: TenantCreate, created_by_id: int = None) -> Tenant:
        """Create a new tenant."""
        existing = db.query(Tenant).filter(Tenant.code == tenant_data.code).first()
        if existing:
            raise ValueError(f"Tenant with code '{tenant_data.code}' already exists")
        
        tenant = Tenant(
            name=tenant_data.name,
            code=tenant_data.code.upper(),
            domain=tenant_data.domain,
            billing_email=tenant_data.billing_email,
            address=tenant_data.address,
            settings=tenant_data.settings or {}
        )
        db.add(tenant)
        db.commit()
        db.refresh(tenant)
        
        AuditService.log(
            db=db,
            action="tenant.created",
            entity_type="tenant",
            entity_id=tenant.id,
            user_id=created_by_id,
            new_values={"name": tenant.name, "code": tenant.code}
        )
        
        logger.info(f"Tenant created: {tenant.code} - {tenant.name}")
        return tenant
    
    @staticmethod
    def get_tenant_by_id(db: Session, tenant_id: int) -> Optional[Tenant]:
        return db.query(Tenant).filter(Tenant.id == tenant_id).first()
    
    @staticmethod
    def get_tenant_by_code(db: Session, code: str) -> Optional[Tenant]:
        return db.query(Tenant).filter(Tenant.code == code.upper()).first()
    
    @staticmethod
    def get_tenants(db: Session, skip: int = 0, limit: int = 100, active_only: bool = True) -> List[Tenant]:
        query = db.query(Tenant)
        if active_only:
            query = query.filter(Tenant.is_active == True)
        return query.offset(skip).limit(limit).all()
    
    @staticmethod
    def update_tenant(db: Session, tenant_id: int, tenant_data: TenantUpdate, updated_by_id: int = None) -> Optional[Tenant]:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            return None
        
        old_values = {"name": tenant.name, "is_active": tenant.is_active}
        update_data = tenant_data.model_dump(exclude_unset=True)
        
        for field, value in update_data.items():
            setattr(tenant, field, value)
        
        db.commit()
        db.refresh(tenant)
        
        AuditService.log(
            db=db,
            action="tenant.updated",
            entity_type="tenant",
            entity_id=tenant.id,
            user_id=updated_by_id,
            old_values=old_values,
            new_values=update_data
        )
        
        return tenant


class OTPService:
    """Service for OTP-based verification."""
    
    @staticmethod
    def generate_otp(length: int = 6) -> str:
        """Generate a numeric OTP."""
        return ''.join(random.choices(string.digits, k=length))
    
    @staticmethod
    def hash_otp(otp: str) -> str:
        """Hash OTP for storage."""
        return hashlib.sha256(otp.encode()).hexdigest()
    
    @staticmethod
    def create_otp(
        db: Session,
        identifier: str,
        purpose: str,
        user_id: int = None,
        expires_minutes: int = 10
    ) -> tuple[OTPToken, str]:
        """Create a new OTP token and return the plain OTP."""
        db.query(OTPToken).filter(
            OTPToken.identifier == identifier,
            OTPToken.purpose == purpose,
            OTPToken.is_used == False
        ).update({"is_used": True})
        db.commit()
        
        otp = OTPService.generate_otp()
        otp_token = OTPToken(
            user_id=user_id,
            identifier=identifier,
            otp_hash=OTPService.hash_otp(otp),
            purpose=purpose,
            expires_at=datetime.utcnow() + timedelta(minutes=expires_minutes)
        )
        db.add(otp_token)
        db.commit()
        db.refresh(otp_token)
        
        logger.info(f"OTP created for {identifier} - purpose: {purpose}")
        return otp_token, otp
    
    @staticmethod
    def verify_otp(db: Session, identifier: str, otp: str, purpose: str) -> bool:
        """Verify an OTP."""
        otp_token = db.query(OTPToken).filter(
            OTPToken.identifier == identifier,
            OTPToken.purpose == purpose,
            OTPToken.is_used == False,
            OTPToken.expires_at > datetime.utcnow()
        ).first()
        
        if not otp_token:
            return False
        
        if otp_token.attempts >= otp_token.max_attempts:
            otp_token.is_used = True
            db.commit()
            return False
        
        if otp_token.otp_hash != OTPService.hash_otp(otp):
            otp_token.attempts += 1
            db.commit()
            return False
        
        otp_token.is_used = True
        otp_token.used_at = datetime.utcnow()
        db.commit()
        
        return True


class InvitationService:
    """Service for invite-based onboarding."""
    
    @staticmethod
    def generate_token() -> str:
        return secrets.token_urlsafe(32)
    
    @staticmethod
    def create_invitation(
        db: Session,
        invitation_data: InvitationCreate,
        invited_by: User,
        tenant_id: int = None,
        expires_days: int = 7
    ) -> Invitation:
        """Create an invitation."""
        existing_pending = db.query(Invitation).filter(
            Invitation.email == invitation_data.email,
            Invitation.status == InvitationStatus.PENDING.value,
            Invitation.expires_at > datetime.utcnow()
        ).first()
        
        if existing_pending:
            raise ValueError("A pending invitation already exists for this email")
        
        existing_user = db.query(User).filter(User.email == invitation_data.email).first()
        if existing_user:
            raise ValueError("A user with this email already exists")
        
        invitation = Invitation(
            tenant_id=tenant_id or invited_by.tenant_id,
            email=invitation_data.email,
            phone=invitation_data.phone,
            role=invitation_data.role,
            token=InvitationService.generate_token(),
            invited_by_id=invited_by.id,
            message=invitation_data.message,
            expires_at=datetime.utcnow() + timedelta(days=expires_days)
        )
        db.add(invitation)
        db.commit()
        db.refresh(invitation)
        
        AuditService.log(
            db=db,
            action="invitation.created",
            entity_type="invitation",
            entity_id=invitation.id,
            user_id=invited_by.id,
            tenant_id=invitation.tenant_id,
            new_values={"email": invitation.email, "role": invitation.role}
        )
        
        event_bus.publish(EventTopics.USER_CREATED, {
            "type": "invitation_sent",
            "email": invitation.email,
            "role": invitation.role,
            "invited_by": invited_by.id
        })
        
        logger.info(f"Invitation created for {invitation.email} by user {invited_by.id}")
        return invitation
    
    @staticmethod
    def get_invitation_by_token(db: Session, token: str) -> Optional[Invitation]:
        return db.query(Invitation).filter(
            Invitation.token == token,
            Invitation.status == InvitationStatus.PENDING.value,
            Invitation.expires_at > datetime.utcnow()
        ).first()
    
    @staticmethod
    def get_invitations(
        db: Session,
        tenant_id: int = None,
        invited_by_id: int = None,
        status: str = None,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[Invitation], int]:
        query = db.query(Invitation)
        
        if tenant_id:
            query = query.filter(Invitation.tenant_id == tenant_id)
        if invited_by_id:
            query = query.filter(Invitation.invited_by_id == invited_by_id)
        if status:
            query = query.filter(Invitation.status == status)
        
        total = query.count()
        invitations = query.order_by(Invitation.created_at.desc()).offset(skip).limit(limit).all()
        return invitations, total
    
    @staticmethod
    def accept_invitation(db: Session, invitation: Invitation, user: User) -> Invitation:
        """Mark invitation as accepted."""
        invitation.status = InvitationStatus.ACCEPTED.value
        invitation.accepted_by_id = user.id
        invitation.accepted_at = datetime.utcnow()
        db.commit()
        db.refresh(invitation)
        
        AuditService.log(
            db=db,
            action="invitation.accepted",
            entity_type="invitation",
            entity_id=invitation.id,
            user_id=user.id,
            tenant_id=invitation.tenant_id
        )
        
        return invitation
    
    @staticmethod
    def revoke_invitation(db: Session, invitation_id: int, revoked_by_id: int) -> Optional[Invitation]:
        invitation = db.query(Invitation).filter(Invitation.id == invitation_id).first()
        if not invitation or invitation.status != InvitationStatus.PENDING.value:
            return None
        
        invitation.status = InvitationStatus.REVOKED.value
        db.commit()
        db.refresh(invitation)
        
        AuditService.log(
            db=db,
            action="invitation.revoked",
            entity_type="invitation",
            entity_id=invitation.id,
            user_id=revoked_by_id,
            tenant_id=invitation.tenant_id
        )
        
        return invitation


class AuthService:
    
    @staticmethod
    def create_user(db: Session, user_data: UserCreate, ip_address: str = None) -> User:
        """Create a new user."""
        existing = db.query(User).filter(
            (User.email == user_data.email) | 
            (User.phone == user_data.phone if user_data.phone else False)
        ).first()
        
        if existing:
            raise ValueError("User with this email or phone already exists")
        
        user = User(
            email=user_data.email,
            phone=user_data.phone,
            password_hash=get_password_hash(user_data.password),
            role=user_data.role,
            first_name=user_data.first_name,
            last_name=user_data.last_name,
            tenant_id=user_data.tenant_id,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        
        AuditService.log(
            db=db,
            action="user.registered",
            entity_type="user",
            entity_id=user.id,
            user_id=user.id,
            tenant_id=user.tenant_id,
            new_values={"email": user.email, "role": user.role},
            ip_address=ip_address
        )
        
        event_bus.publish(EventTopics.USER_CREATED, {
            "user_id": user.id,
            "email": user.email,
            "role": user.role,
            "tenant_id": user.tenant_id
        })
        
        logger.info(f"User created: {user.email} with role {user.role}")
        return user
    
    @staticmethod
    def create_user_from_invitation(
        db: Session,
        invitation: Invitation,
        password: str,
        first_name: str = None,
        last_name: str = None,
        ip_address: str = None
    ) -> User:
        """Create a user from an invitation."""
        user = User(
            email=invitation.email,
            phone=invitation.phone,
            password_hash=get_password_hash(password),
            role=invitation.role,
            first_name=first_name,
            last_name=last_name,
            tenant_id=invitation.tenant_id,
            invited_by=invitation.invited_by_id,
            is_email_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        
        InvitationService.accept_invitation(db, invitation, user)
        
        AuditService.log(
            db=db,
            action="user.registered_via_invite",
            entity_type="user",
            entity_id=user.id,
            user_id=user.id,
            tenant_id=user.tenant_id,
            new_values={"email": user.email, "role": user.role, "invitation_id": invitation.id},
            ip_address=ip_address
        )
        
        event_bus.publish(EventTopics.USER_CREATED, {
            "user_id": user.id,
            "email": user.email,
            "role": user.role,
            "tenant_id": user.tenant_id,
            "invited_by": invitation.invited_by_id
        })
        
        logger.info(f"User created from invitation: {user.email}")
        return user
    
    @staticmethod
    def authenticate_user(db: Session, email: str, password: str, ip_address: str = None) -> Optional[User]:
        """Authenticate user with email and password."""
        user = db.query(User).filter(User.email == email).first()
        if not user:
            AuditService.log(
                db=db,
                action="user.login_failed",
                entity_type="user",
                new_values={"email": email, "reason": "user_not_found"},
                ip_address=ip_address,
                status="failed"
            )
            return None
        
        if not verify_password(password, user.password_hash):
            AuditService.log(
                db=db,
                action="user.login_failed",
                entity_type="user",
                entity_id=user.id,
                user_id=user.id,
                tenant_id=user.tenant_id,
                new_values={"reason": "invalid_password"},
                ip_address=ip_address,
                status="failed"
            )
            return None
        
        user.last_login = datetime.utcnow()
        db.commit()
        
        AuditService.log(
            db=db,
            action="user.login",
            entity_type="user",
            entity_id=user.id,
            user_id=user.id,
            tenant_id=user.tenant_id,
            ip_address=ip_address
        )
        
        return user
    
    @staticmethod
    def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
        """Get user by ID."""
        return db.query(User).filter(User.id == user_id).first()
    
    @staticmethod
    def get_user_by_email(db: Session, email: str) -> Optional[User]:
        """Get user by email."""
        return db.query(User).filter(User.email == email).first()
    
    @staticmethod
    def get_users(
        db: Session,
        tenant_id: int = None,
        role: str = None,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[User], int]:
        """Get list of users with filtering."""
        query = db.query(User)
        if tenant_id:
            query = query.filter(User.tenant_id == tenant_id)
        if role:
            query = query.filter(User.role == role)
        
        total = query.count()
        users = query.offset(skip).limit(limit).all()
        return users, total
    
    @staticmethod
    def update_user(db: Session, user_id: int, user_data: UserUpdate, updated_by_id: int = None) -> Optional[User]:
        """Update user information."""
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return None
        
        old_values = {"first_name": user.first_name, "last_name": user.last_name, "phone": user.phone}
        update_data = user_data.model_dump(exclude_unset=True)
        
        for field, value in update_data.items():
            setattr(user, field, value)
        
        db.commit()
        db.refresh(user)
        
        AuditService.log(
            db=db,
            action="user.updated",
            entity_type="user",
            entity_id=user.id,
            user_id=updated_by_id or user.id,
            tenant_id=user.tenant_id,
            old_values=old_values,
            new_values=update_data
        )
        
        return user
    
    @staticmethod
    def generate_tokens(user: User) -> dict:
        """Generate access and refresh tokens for user."""
        token_data = {
            "sub": str(user.id),
            "email": user.email,
            "role": user.role,
            "tenant_id": user.tenant_id
        }
        return {
            "access_token": create_access_token(token_data),
            "refresh_token": create_refresh_token(token_data),
            "token_type": "bearer",
            "expires_in": 3600
        }
    
    @staticmethod
    def change_password(
        db: Session,
        user_id: int,
        old_password: str,
        new_password: str,
        ip_address: str = None
    ) -> bool:
        """Change user password."""
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return False
        if not verify_password(old_password, user.password_hash):
            AuditService.log(
                db=db,
                action="user.password_change_failed",
                entity_type="user",
                entity_id=user.id,
                user_id=user.id,
                tenant_id=user.tenant_id,
                new_values={"reason": "invalid_old_password"},
                ip_address=ip_address,
                status="failed"
            )
            return False
        
        user.password_hash = get_password_hash(new_password)
        db.commit()
        
        AuditService.log(
            db=db,
            action="user.password_changed",
            entity_type="user",
            entity_id=user.id,
            user_id=user.id,
            tenant_id=user.tenant_id,
            ip_address=ip_address
        )
        
        return True
    
    @staticmethod
    def reset_password_request(db: Session, email: str, ip_address: str = None) -> Optional[tuple[OTPToken, str]]:
        """Request password reset - creates OTP."""
        user = db.query(User).filter(User.email == email).first()
        if not user:
            return None
        
        otp_token, otp = OTPService.create_otp(
            db=db,
            identifier=email,
            purpose=OTPPurpose.PASSWORD_RESET.value,
            user_id=user.id
        )
        
        AuditService.log(
            db=db,
            action="user.password_reset_requested",
            entity_type="user",
            entity_id=user.id,
            user_id=user.id,
            tenant_id=user.tenant_id,
            ip_address=ip_address
        )
        
        return otp_token, otp
    
    @staticmethod
    def reset_password_confirm(
        db: Session,
        email: str,
        otp: str,
        new_password: str,
        ip_address: str = None
    ) -> bool:
        """Confirm password reset with OTP."""
        if not OTPService.verify_otp(db, email, otp, OTPPurpose.PASSWORD_RESET.value):
            return False
        
        user = db.query(User).filter(User.email == email).first()
        if not user:
            return False
        
        user.password_hash = get_password_hash(new_password)
        db.commit()
        
        AuditService.log(
            db=db,
            action="user.password_reset_completed",
            entity_type="user",
            entity_id=user.id,
            user_id=user.id,
            tenant_id=user.tenant_id,
            ip_address=ip_address
        )
        
        return True
    
    @staticmethod
    def verify_email(db: Session, email: str, otp: str) -> bool:
        """Verify email with OTP."""
        if not OTPService.verify_otp(db, email, otp, OTPPurpose.EMAIL_VERIFICATION.value):
            return False
        
        user = db.query(User).filter(User.email == email).first()
        if user:
            user.is_email_verified = True
            db.commit()
        
        return True
    
    @staticmethod
    def verify_phone(db: Session, phone: str, otp: str) -> bool:
        """Verify phone with OTP."""
        if not OTPService.verify_otp(db, phone, otp, OTPPurpose.PHONE_VERIFICATION.value):
            return False
        
        user = db.query(User).filter(User.phone == phone).first()
        if user:
            user.is_phone_verified = True
            db.commit()
        
        return True
    
    @staticmethod
    def deactivate_user(db: Session, user_id: int, deactivated_by_id: int, ip_address: str = None) -> bool:
        """Deactivate a user account."""
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return False
        
        user.is_active = False
        db.commit()
        
        AuditService.log(
            db=db,
            action="user.deactivated",
            entity_type="user",
            entity_id=user.id,
            user_id=deactivated_by_id,
            tenant_id=user.tenant_id,
            ip_address=ip_address
        )
        
        return True
    
    @staticmethod
    def reactivate_user(db: Session, user_id: int, reactivated_by_id: int, ip_address: str = None) -> bool:
        """Reactivate a user account."""
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return False
        
        user.is_active = True
        db.commit()
        
        AuditService.log(
            db=db,
            action="user.reactivated",
            entity_type="user",
            entity_id=user.id,
            user_id=reactivated_by_id,
            tenant_id=user.tenant_id,
            ip_address=ip_address
        )
        
        return True


class LoginAttemptService:
    """Service for tracking login attempts and brute force protection."""
    
    MAX_FAILED_ATTEMPTS = 5
    LOCKOUT_DURATION_MINUTES = 15
    
    @staticmethod
    def _utcnow():
        """Get current UTC time as timezone-naive datetime for consistency."""
        return datetime.utcnow()
    
    @staticmethod
    def _make_naive(dt):
        """Convert timezone-aware datetime to naive UTC datetime."""
        if dt is None:
            return None
        if dt.tzinfo is not None:
            return dt.replace(tzinfo=None)
        return dt
    
    @staticmethod
    def record_attempt(
        db: Session,
        identifier: str,
        ip_address: str = None,
        success: bool = False,
        user_agent: str = None,
        failure_reason: str = None
    ):
        """Record a login attempt."""
        from .models import LoginAttempt
        
        attempt = LoginAttempt(
            identifier=identifier,
            ip_address=ip_address,
            success=success,
            user_agent=user_agent,
            failure_reason=failure_reason,
            attempt_time=LoginAttemptService._utcnow()
        )
        db.add(attempt)
        db.commit()
        return attempt
    
    @staticmethod
    def is_locked_out(db: Session, identifier: str) -> tuple[bool, int]:
        """Check if identifier is locked out due to failed attempts.
        
        Returns: (is_locked, remaining_minutes)
        """
        from .models import LoginAttempt
        
        now = LoginAttemptService._utcnow()
        lockout_window = now - timedelta(minutes=LoginAttemptService.LOCKOUT_DURATION_MINUTES)
        
        failed_attempts = db.query(LoginAttempt).filter(
            LoginAttempt.identifier == identifier,
            LoginAttempt.success == False,
            LoginAttempt.attempt_time > lockout_window
        ).count()
        
        if failed_attempts >= LoginAttemptService.MAX_FAILED_ATTEMPTS:
            last_attempt = db.query(LoginAttempt).filter(
                LoginAttempt.identifier == identifier,
                LoginAttempt.success == False
            ).order_by(LoginAttempt.attempt_time.desc()).first()
            
            if last_attempt:
                attempt_time = LoginAttemptService._make_naive(last_attempt.attempt_time)
                unlock_time = attempt_time + timedelta(minutes=LoginAttemptService.LOCKOUT_DURATION_MINUTES)
                remaining = (unlock_time - now).total_seconds() / 60
                return True, max(0, int(remaining))
        
        return False, 0
    
    @staticmethod
    def get_recent_attempts(db: Session, identifier: str, limit: int = 10):
        """Get recent login attempts for an identifier."""
        from .models import LoginAttempt
        
        return db.query(LoginAttempt).filter(
            LoginAttempt.identifier == identifier
        ).order_by(LoginAttempt.attempt_time.desc()).limit(limit).all()
    
    @staticmethod
    def clear_attempts(db: Session, identifier: str):
        """Clear login attempts for an identifier (after successful login)."""
        from .models import LoginAttempt
        
        lockout_window = LoginAttemptService._utcnow() - timedelta(minutes=LoginAttemptService.LOCKOUT_DURATION_MINUTES)
        db.query(LoginAttempt).filter(
            LoginAttempt.identifier == identifier,
            LoginAttempt.attempt_time > lockout_window
        ).delete()
        db.commit()


class TokenBlacklistService:
    """Service for managing token blacklist (logout functionality)."""
    
    @staticmethod
    def blacklist_token(
        db: Session,
        token_jti: str,
        user_id: int,
        expires_at: datetime,
        reason: str = "logout"
    ):
        """Add a token to the blacklist."""
        from .models import TokenBlacklist
        
        try:
            existing = db.query(TokenBlacklist).filter(
                TokenBlacklist.token_jti == token_jti
            ).first()
            
            if existing:
                return existing
            
            blacklisted = TokenBlacklist(
                token_jti=token_jti,
                user_id=user_id,
                expires_at=expires_at,
                reason=reason
            )
            db.add(blacklisted)
            db.commit()
            db.refresh(blacklisted)
            return blacklisted
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to blacklist token: {e}")
            raise
    
    @staticmethod
    def is_blacklisted(db: Session, token_jti: str) -> bool:
        """Check if a token is blacklisted."""
        from .models import TokenBlacklist
        
        return db.query(TokenBlacklist).filter(
            TokenBlacklist.token_jti == token_jti
        ).first() is not None
    
    @staticmethod
    def cleanup_expired(db: Session) -> int:
        """Remove expired tokens from blacklist."""
        from .models import TokenBlacklist
        
        try:
            now = datetime.utcnow()
            deleted = db.query(TokenBlacklist).filter(
                TokenBlacklist.expires_at < now
            ).delete()
            db.commit()
            return deleted
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to cleanup expired tokens: {e}")
            raise
    
    @staticmethod
    def blacklist_all_user_tokens(db: Session, user_id: int, reason: str = "logout_all"):
        """Revoke all refresh tokens for a user (logout from all devices)."""
        from .models import RefreshToken
        
        try:
            db.query(RefreshToken).filter(
                RefreshToken.user_id == user_id,
                RefreshToken.is_revoked == False
            ).update({
                RefreshToken.is_revoked: True,
                RefreshToken.revoked_at: datetime.utcnow()
            })
            db.commit()
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to revoke user tokens: {e}")
            raise
