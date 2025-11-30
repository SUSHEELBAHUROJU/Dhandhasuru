from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from core.database import get_db
from core.security import require_role, RoleChecker
from services.auth_service.models import User
from services.credit_scoring_service.service import CreditScoringService
from services.credit_scoring_service.schemas import CreditLimitAssign
from .schemas import AuditLogResponse, KPIResponse, DashboardStats, ManualCreditOverride
from .service import AdminService

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/kpis", response_model=KPIResponse)
async def get_kpis(
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get platform KPIs (admin only, tenant-scoped)."""
    kpis = AdminService.get_kpis(db, tenant_id=current_user.tenant_id)
    return kpis


@router.get("/dashboard", response_model=DashboardStats)
async def get_dashboard(
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get dashboard statistics (admin only, tenant-scoped)."""
    stats = AdminService.get_dashboard_stats(db, tenant_id=current_user.tenant_id)
    return stats


@router.get("/audits")
async def get_audit_logs(
    user_id: Optional[int] = None,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get audit logs (admin only, tenant-scoped)."""
    logs, total = AdminService.get_audit_logs(
        db, 
        tenant_id=current_user.tenant_id,
        user_id=user_id, 
        action=action, 
        entity_type=entity_type,
        from_date=from_date,
        to_date=to_date,
        skip=skip, 
        limit=limit
    )
    return {"logs": logs, "total": total, "skip": skip, "limit": limit}


@router.post("/credit-override")
async def manual_credit_override(
    data: ManualCreditOverride,
    request: Request,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Manual credit limit override (admin only, tenant-scoped)."""
    try:
        old_limit = CreditScoringService.get_credit_limit(db, data.retailer_id)
        old_value = {"limit_total": old_limit.limit_total} if old_limit else None
        
        credit_data = CreditLimitAssign(
            retailer_id=data.retailer_id,
            limit_total=data.new_limit
        )
        new_limit = CreditScoringService.assign_credit_limit(db, credit_data, current_user.id)
        
        AdminService.log_audit(
            db,
            user_id=current_user.id,
            action="credit_limit_override",
            entity_type="credit_limit",
            entity_id=data.retailer_id,
            old_value=old_value,
            new_value={"limit_total": data.new_limit, "reason": data.reason},
            ip_address=request.client.host if request.client else None,
            tenant_id=current_user.tenant_id
        )
        
        return {
            "success": True,
            "retailer_id": data.retailer_id,
            "new_limit": data.new_limit,
            "reason": data.reason
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/reconciliation")
async def get_reconciliation(
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get reconciliation data (admin only, tenant-scoped)."""
    data = AdminService.get_reconciliation_data(db, tenant_id=current_user.tenant_id)
    return data


@router.get("/users")
async def get_users(
    role: Optional[str] = None,
    is_active: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get users (admin only, tenant-scoped)."""
    users, total = AdminService.get_users(
        db, 
        tenant_id=current_user.tenant_id,
        role=role,
        is_active=is_active,
        skip=skip, 
        limit=limit
    )
    return {"users": users, "total": total, "skip": skip, "limit": limit}


@router.get("/retailers")
async def get_retailers(
    kyc_status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get retailers (admin only, tenant-scoped)."""
    retailers, total = AdminService.get_retailers(
        db, 
        tenant_id=current_user.tenant_id,
        kyc_status=kyc_status,
        skip=skip, 
        limit=limit
    )
    return {"retailers": retailers, "total": total, "skip": skip, "limit": limit}


@router.get("/suppliers")
async def get_suppliers(
    kyc_status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get suppliers (admin only, tenant-scoped)."""
    suppliers, total = AdminService.get_suppliers(
        db, 
        tenant_id=current_user.tenant_id,
        kyc_status=kyc_status,
        skip=skip, 
        limit=limit
    )
    return {"suppliers": suppliers, "total": total, "skip": skip, "limit": limit}


@router.post("/users/{user_id}/activate")
async def activate_user(
    user_id: int,
    request: Request,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Activate a user (admin only, tenant-scoped)."""
    try:
        user = AdminService.activate_user(db, user_id, tenant_id=current_user.tenant_id)
        AdminService.log_audit(
            db,
            user_id=current_user.id,
            action="user_activated",
            entity_type="user",
            entity_id=user_id,
            old_value={"is_active": False},
            new_value={"is_active": True},
            ip_address=request.client.host if request.client else None,
            tenant_id=current_user.tenant_id
        )
        return {"success": True, "user_id": user_id, "is_active": True}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/users/{user_id}/deactivate")
async def deactivate_user(
    user_id: int,
    request: Request,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Deactivate a user (admin only, tenant-scoped)."""
    try:
        user = AdminService.deactivate_user(db, user_id, tenant_id=current_user.tenant_id)
        AdminService.log_audit(
            db,
            user_id=current_user.id,
            action="user_deactivated",
            entity_type="user",
            entity_id=user_id,
            old_value={"is_active": True},
            new_value={"is_active": False},
            ip_address=request.client.host if request.client else None,
            tenant_id=current_user.tenant_id
        )
        return {"success": True, "user_id": user_id, "is_active": False}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
