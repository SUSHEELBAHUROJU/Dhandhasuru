from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from typing import Optional
from core.database import get_db
from core.security import get_current_user, decode_token, require_role, RoleChecker
from .schemas import (
    UserCreate, UserCreateWithInvite, UserLogin, UserResponse, UserListResponse,
    Token, TokenRefresh, UserUpdate, PasswordChange, PasswordReset, PasswordResetConfirm,
    TenantCreate, TenantUpdate, TenantResponse,
    InvitationCreate, InvitationResponse, InvitationListResponse,
    OTPRequest, OTPVerify,
    AuditLogResponse, AuditLogListResponse, AuditLogFilter
)
from .service import AuthService, TenantService, InvitationService, OTPService, AuditService
from .models import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


def get_client_ip(request: Request) -> str:
    """Extract client IP from request."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_data: UserCreate, request: Request, db: Session = Depends(get_db)):
    """Register a new user."""
    try:
        user = AuthService.create_user(db, user_data, ip_address=get_client_ip(request))
        return user
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/register/invite", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_with_invitation(
    user_data: UserCreateWithInvite,
    request: Request,
    db: Session = Depends(get_db)
):
    """Register a new user using an invitation token."""
    invitation = InvitationService.get_invitation_by_token(db, user_data.invitation_token)
    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired invitation token"
        )
    
    try:
        user = AuthService.create_user_from_invitation(
            db=db,
            invitation=invitation,
            password=user_data.password,
            first_name=user_data.first_name,
            last_name=user_data.last_name,
            ip_address=get_client_ip(request)
        )
        return user
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/login", response_model=Token)
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """Login and get access/refresh tokens with brute force protection."""
    from .service import LoginAttemptService
    
    ip_address = get_client_ip(request)
    user_agent = request.headers.get("user-agent", "")
    
    is_locked, remaining_minutes = LoginAttemptService.is_locked_out(db, form_data.username)
    if is_locked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Account temporarily locked. Try again in {remaining_minutes} minutes.",
            headers={"Retry-After": str(remaining_minutes * 60)}
        )
    
    user = AuthService.authenticate_user(
        db, form_data.username, form_data.password,
        ip_address=ip_address
    )
    if not user:
        LoginAttemptService.record_attempt(
            db, form_data.username, ip_address, 
            success=False, user_agent=user_agent,
            failure_reason="invalid_credentials"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user.is_active:
        LoginAttemptService.record_attempt(
            db, form_data.username, ip_address,
            success=False, user_agent=user_agent,
            failure_reason="account_disabled"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )
    
    LoginAttemptService.record_attempt(
        db, form_data.username, ip_address,
        success=True, user_agent=user_agent
    )
    LoginAttemptService.clear_attempts(db, form_data.username)
    
    tokens = AuthService.generate_tokens(user)
    return tokens


@router.post("/logout")
async def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Logout and invalidate current token."""
    from .service import TokenBlacklistService, AuditService
    from datetime import datetime, timedelta
    from core.security import decode_token_full
    
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        decoded = decode_token_full(token)
        if decoded:
            TokenBlacklistService.blacklist_token(
                db=db,
                token_jti=decoded.jti or str(decoded.user_id),
                user_id=current_user.id,
                expires_at=decoded.exp or datetime.utcnow() + timedelta(hours=1),
                reason="logout"
            )
    
    AuditService.log(
        db=db,
        action="user.logout",
        entity_type="user",
        entity_id=current_user.id,
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        ip_address=get_client_ip(request)
    )
    
    return {"message": "Successfully logged out"}


@router.post("/logout/all")
async def logout_all_devices(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Logout from all devices by invalidating all refresh tokens and blacklisting access tokens."""
    from .service import TokenBlacklistService, AuditService
    from datetime import datetime, timedelta
    from core.security import decode_token_full
    
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        decoded = decode_token_full(token)
        if decoded and decoded.jti:
            TokenBlacklistService.blacklist_token(
                db=db,
                token_jti=decoded.jti,
                user_id=current_user.id,
                expires_at=decoded.exp or datetime.utcnow() + timedelta(hours=1),
                reason="logout_all"
            )
    
    TokenBlacklistService.blacklist_all_user_tokens(db, current_user.id, "logout_all")
    
    AuditService.log(
        db=db,
        action="user.logout_all",
        entity_type="user",
        entity_id=current_user.id,
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        ip_address=get_client_ip(request)
    )
    
    return {"message": "Successfully logged out from all devices"}


@router.post("/refresh", response_model=Token)
def refresh_token(token_data: TokenRefresh, db: Session = Depends(get_db)):
    """Refresh access token using refresh token."""
    decoded = decode_token(token_data.refresh_token)
    if not decoded:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    user = AuthService.get_user_by_id(db, decoded.user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    tokens = AuthService.generate_tokens(user)
    return tokens


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user information."""
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    user_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update current user information."""
    updated_user = AuthService.update_user(db, current_user.id, user_data, updated_by_id=current_user.id)
    return updated_user


@router.post("/change-password")
async def change_password(
    password_data: PasswordChange,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Change current user password."""
    success = AuthService.change_password(
        db, current_user.id, 
        password_data.old_password, 
        password_data.new_password,
        ip_address=get_client_ip(request)
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid current password"
        )
    return {"message": "Password changed successfully"}


@router.post("/password-reset/request")
async def request_password_reset(
    reset_data: PasswordReset,
    request: Request,
    db: Session = Depends(get_db)
):
    """Request password reset - sends OTP to email."""
    result = AuthService.reset_password_request(db, reset_data.email, ip_address=get_client_ip(request))
    return {"message": "If the email exists, a password reset OTP has been sent"}


@router.post("/password-reset/confirm")
async def confirm_password_reset(
    reset_data: PasswordResetConfirm,
    request: Request,
    db: Session = Depends(get_db)
):
    """Confirm password reset with OTP."""
    user = AuthService.get_user_by_email(db, reset_data.token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid reset request"
        )
    
    success = AuthService.reset_password_confirm(
        db, reset_data.token, reset_data.otp, reset_data.new_password,
        ip_address=get_client_ip(request)
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP"
        )
    return {"message": "Password reset successfully"}


@router.post("/otp/request")
async def request_otp(otp_data: OTPRequest, db: Session = Depends(get_db)):
    """Request an OTP for verification."""
    otp_token, otp = OTPService.create_otp(
        db=db,
        identifier=otp_data.identifier,
        purpose=otp_data.purpose
    )
    return {"message": "OTP sent successfully", "expires_at": otp_token.expires_at}


@router.post("/otp/verify")
async def verify_otp(otp_data: OTPVerify, db: Session = Depends(get_db)):
    """Verify an OTP."""
    success = OTPService.verify_otp(db, otp_data.identifier, otp_data.otp, otp_data.purpose)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP"
        )
    return {"message": "OTP verified successfully"}


@router.post("/verify-email")
async def verify_email(otp_data: OTPVerify, db: Session = Depends(get_db)):
    """Verify email with OTP."""
    success = AuthService.verify_email(db, otp_data.identifier, otp_data.otp)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP"
        )
    return {"message": "Email verified successfully"}


@router.post("/verify-phone")
async def verify_phone(otp_data: OTPVerify, db: Session = Depends(get_db)):
    """Verify phone with OTP."""
    success = AuthService.verify_phone(db, otp_data.identifier, otp_data.otp)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP"
        )
    return {"message": "Phone verified successfully"}


@router.get("/users", response_model=UserListResponse)
async def list_users(
    role: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List all users (admin only)."""
    users, total = AuthService.get_users(
        db, tenant_id=current_user.tenant_id, role=role, skip=skip, limit=limit
    )
    return {"users": users, "total": total, "skip": skip, "limit": limit}


@router.get("/users/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get user by ID (admin only)."""
    user = AuthService.get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return user


@router.post("/users/{user_id}/deactivate")
async def deactivate_user(
    user_id: int,
    request: Request,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Deactivate a user account (admin only)."""
    success = AuthService.deactivate_user(
        db, user_id, current_user.id, ip_address=get_client_ip(request)
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return {"message": "User deactivated successfully"}


@router.post("/users/{user_id}/reactivate")
async def reactivate_user(
    user_id: int,
    request: Request,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Reactivate a user account (admin only)."""
    success = AuthService.reactivate_user(
        db, user_id, current_user.id, ip_address=get_client_ip(request)
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return {"message": "User reactivated successfully"}


tenants_router = APIRouter(prefix="/tenants", tags=["Tenants"])


@tenants_router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    tenant_data: TenantCreate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a new tenant (admin only)."""
    try:
        tenant = TenantService.create_tenant(db, tenant_data, created_by_id=current_user.id)
        return tenant
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@tenants_router.get("", response_model=list[TenantResponse])
async def list_tenants(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List all tenants (admin only)."""
    return TenantService.get_tenants(db, skip=skip, limit=limit)


@tenants_router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get tenant by ID (admin only)."""
    tenant = TenantService.get_tenant_by_id(db, tenant_id)
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found"
        )
    return tenant


@tenants_router.put("/{tenant_id}", response_model=TenantResponse)
async def update_tenant(
    tenant_id: int,
    tenant_data: TenantUpdate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Update a tenant (admin only)."""
    tenant = TenantService.update_tenant(db, tenant_id, tenant_data, updated_by_id=current_user.id)
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found"
        )
    return tenant


invitations_router = APIRouter(prefix="/invitations", tags=["Invitations"])


@invitations_router.post("", response_model=InvitationResponse, status_code=status.HTTP_201_CREATED)
async def create_invitation(
    invitation_data: InvitationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create an invitation to onboard a new user."""
    allowed_roles = {
        "admin": ["retailer", "supplier", "fintech", "admin", "auditor"],
        "supplier": ["retailer"],
        "fintech": [],
        "retailer": [],
        "auditor": []
    }
    
    if invitation_data.role not in allowed_roles.get(current_user.role, []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You cannot invite users with role '{invitation_data.role}'"
        )
    
    try:
        invitation = InvitationService.create_invitation(
            db=db,
            invitation_data=invitation_data,
            invited_by=current_user,
            tenant_id=current_user.tenant_id
        )
        return invitation
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@invitations_router.get("", response_model=InvitationListResponse)
async def list_invitations(
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List invitations sent by the current user or in tenant (admin sees all in tenant)."""
    if current_user.role == "admin":
        invitations, total = InvitationService.get_invitations(
            db, tenant_id=current_user.tenant_id, status=status, skip=skip, limit=limit
        )
    else:
        invitations, total = InvitationService.get_invitations(
            db, invited_by_id=current_user.id, status=status, skip=skip, limit=limit
        )
    return {"invitations": invitations, "total": total}


@invitations_router.get("/{token}", response_model=InvitationResponse)
async def get_invitation_by_token(token: str, db: Session = Depends(get_db)):
    """Get invitation details by token (public endpoint for registration)."""
    invitation = InvitationService.get_invitation_by_token(db, token)
    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation not found or expired"
        )
    return invitation


@invitations_router.delete("/{invitation_id}")
async def revoke_invitation(
    invitation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Revoke a pending invitation."""
    invitation = InvitationService.revoke_invitation(db, invitation_id, current_user.id)
    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation not found or already processed"
        )
    return {"message": "Invitation revoked successfully"}


audit_router = APIRouter(prefix="/audit", tags=["Audit Logs"])


@audit_router.get("", response_model=AuditLogListResponse)
async def list_audit_logs(
    user_id: Optional[int] = None,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List audit logs (admin only)."""
    logs, total = AuditService.get_logs(
        db=db,
        tenant_id=current_user.tenant_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        skip=skip,
        limit=limit
    )
    return {"logs": logs, "total": total, "skip": skip, "limit": limit}


@audit_router.get("/actions")
async def list_audit_actions(
    current_user: User = Depends(require_role([RoleChecker.ADMIN]))
):
    """List available audit actions for filtering."""
    return {
        "actions": [
            "user.registered", "user.registered_via_invite", "user.login", "user.login_failed",
            "user.updated", "user.password_changed", "user.password_change_failed",
            "user.password_reset_requested", "user.password_reset_completed",
            "user.deactivated", "user.reactivated",
            "tenant.created", "tenant.updated",
            "invitation.created", "invitation.accepted", "invitation.revoked"
        ]
    }
