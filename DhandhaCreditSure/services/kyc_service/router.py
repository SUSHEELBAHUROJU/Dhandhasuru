from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from core.database import get_db
from core.security import get_current_user, require_role, RoleChecker
from services.auth_service.models import User
from .schemas import (
    RetailerOnboard, RetailerKYCSubmit, RetailerUpdate, RetailerResponse, 
    RetailerDetailResponse, SupplierOnboard, SupplierResponse, 
    KYCStatusResponse, KYCApproveReject
)
from .service import KYCService

router = APIRouter(prefix="/kyc", tags=["KYC & Onboarding"])


@router.post("/retailer/onboard", response_model=RetailerResponse, status_code=status.HTTP_201_CREATED)
async def onboard_retailer(
    data: RetailerOnboard,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create retailer profile for current user."""
    if current_user.role != RoleChecker.RETAILER:
        raise HTTPException(status_code=403, detail="Only retailers can create retailer profiles")
    
    try:
        retailer = KYCService.create_retailer(db, current_user.id, data)
        return retailer
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/retailer/submit", response_model=RetailerDetailResponse)
async def submit_kyc_documents(
    data: RetailerKYCSubmit,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Submit KYC documents for verification."""
    retailer = KYCService.get_retailer_by_user(db, current_user.id)
    if not retailer:
        raise HTTPException(status_code=404, detail="Retailer profile not found")
    
    try:
        updated = KYCService.submit_kyc(db, retailer.id, data)
        return updated
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/retailer/status", response_model=KYCStatusResponse)
async def get_kyc_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get KYC status for current retailer."""
    retailer = KYCService.get_retailer_by_user(db, current_user.id)
    if not retailer:
        raise HTTPException(status_code=404, detail="Retailer profile not found")
    
    return KYCStatusResponse(
        retailer_id=retailer.id,
        kyc_status=retailer.kyc_status,
        rejection_reason=retailer.kyc_rejection_reason,
        verified_at=retailer.kyc_verified_at
    )


@router.get("/retailer/me", response_model=RetailerDetailResponse)
async def get_my_retailer_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current user's retailer profile."""
    retailer = KYCService.get_retailer_by_user(db, current_user.id)
    if not retailer:
        raise HTTPException(status_code=404, detail="Retailer profile not found")
    return retailer


@router.get("/retailers", response_model=List[RetailerResponse])
async def list_retailers(
    kyc_status: str = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """List all retailers (admin/supplier only)."""
    retailers = KYCService.get_retailers(db, kyc_status=kyc_status, skip=skip, limit=limit)
    return retailers


@router.get("/retailers/{retailer_id}", response_model=RetailerDetailResponse)
async def get_retailer(
    retailer_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Get retailer by ID (admin/supplier only)."""
    retailer = KYCService.get_retailer(db, retailer_id)
    if not retailer:
        raise HTTPException(status_code=404, detail="Retailer not found")
    return retailer


@router.post("/retailers/{retailer_id}/approve", response_model=RetailerDetailResponse)
async def approve_retailer_kyc(
    retailer_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Approve retailer KYC (admin only)."""
    try:
        retailer = KYCService.approve_kyc(db, retailer_id)
        return retailer
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/retailers/{retailer_id}/reject", response_model=RetailerDetailResponse)
async def reject_retailer_kyc(
    retailer_id: int,
    data: KYCApproveReject,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Reject retailer KYC (admin only)."""
    if not data.rejection_reason:
        raise HTTPException(status_code=400, detail="Rejection reason is required")
    
    try:
        retailer = KYCService.reject_kyc(db, retailer_id, data.rejection_reason)
        return retailer
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/supplier/onboard", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
async def onboard_supplier(
    data: SupplierOnboard,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create supplier profile for current user."""
    if current_user.role != RoleChecker.SUPPLIER:
        raise HTTPException(status_code=403, detail="Only suppliers can create supplier profiles")
    
    try:
        supplier = KYCService.create_supplier(db, current_user.id, data)
        return supplier
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/supplier/me", response_model=SupplierResponse)
async def get_my_supplier_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current user's supplier profile."""
    supplier = KYCService.get_supplier_by_user(db, current_user.id)
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier profile not found")
    return supplier


@router.get("/suppliers", response_model=List[SupplierResponse])
async def list_suppliers(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List all suppliers (admin only)."""
    suppliers = KYCService.get_suppliers(db, skip=skip, limit=limit)
    return suppliers
