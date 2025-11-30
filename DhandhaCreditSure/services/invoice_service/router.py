from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from core.database import get_db
from core.security import get_current_user, require_role, RoleChecker
from services.auth_service.models import User
from services.kyc_service.service import KYCService
from .schemas import (
    InvoiceCreate, InvoiceUpdate, PODUpload, 
    InvoiceResponse, InvoiceDetailResponse, InvoicePayment,
    StatusTransition, DisputeRaise, DisputeResolve,
    RecordPaymentRequest, CancelInvoice,
    InvoicePaymentResponse, StatusHistoryResponse, TransitionInfoResponse,
    SupplierSummaryResponse, RetailerSummaryResponse
)
from .service import InvoiceService

router = APIRouter(prefix="/invoices", tags=["Invoices"])


@router.post("", response_model=InvoiceDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_invoice(
    data: InvoiceCreate,
    as_draft: bool = Query(False, description="Create as draft invoice"),
    current_user: User = Depends(require_role([RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Create a new invoice (supplier only). Set as_draft=true to create a draft."""
    supplier = KYCService.get_supplier_by_user(db, current_user.id)
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier profile not found")
    
    try:
        invoice = InvoiceService.create_invoice(
            db, supplier.id, data, 
            tenant_id=current_user.tenant_id,
            as_draft=as_draft
        )
        return invoice
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=List[InvoiceResponse])
async def list_invoices(
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List invoices based on user role with tenant isolation."""
    tenant_id = current_user.tenant_id
    
    if current_user.role == RoleChecker.SUPPLIER:
        supplier = KYCService.get_supplier_by_user(db, current_user.id)
        if not supplier:
            raise HTTPException(status_code=404, detail="Supplier profile not found")
        invoices = InvoiceService.get_invoices(
            db, supplier_id=supplier.id, status=status, 
            skip=skip, limit=limit, tenant_id=tenant_id
        )
    elif current_user.role == RoleChecker.RETAILER:
        retailer = KYCService.get_retailer_by_user(db, current_user.id)
        if not retailer:
            raise HTTPException(status_code=404, detail="Retailer profile not found")
        invoices = InvoiceService.get_invoices(
            db, retailer_id=retailer.id, status=status, 
            skip=skip, limit=limit, tenant_id=tenant_id
        )
    elif current_user.role == RoleChecker.ADMIN:
        invoices = InvoiceService.get_invoices(
            db, status=status, skip=skip, limit=limit, tenant_id=tenant_id
        )
    else:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return invoices


@router.get("/{invoice_id}", response_model=InvoiceDetailResponse)
async def get_invoice(
    invoice_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get invoice by ID with tenant isolation."""
    invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id=current_user.tenant_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    if current_user.role == RoleChecker.SUPPLIER:
        supplier = KYCService.get_supplier_by_user(db, current_user.id)
        if not supplier or invoice.supplier_id != supplier.id:
            raise HTTPException(status_code=403, detail="Access denied")
    elif current_user.role == RoleChecker.RETAILER:
        retailer = KYCService.get_retailer_by_user(db, current_user.id)
        if not retailer or invoice.retailer_id != retailer.id:
            raise HTTPException(status_code=403, detail="Access denied")
    
    return invoice


@router.get("/{invoice_id}/transitions", response_model=TransitionInfoResponse)
async def get_valid_transitions(
    invoice_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get valid status transitions for an invoice."""
    try:
        result = InvoiceService.get_valid_transitions(
            db, invoice_id, tenant_id=current_user.tenant_id
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{invoice_id}/transition", response_model=InvoiceDetailResponse)
async def transition_status(
    invoice_id: int,
    data: StatusTransition,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Transition invoice to a new status (respects state machine rules)."""
    try:
        invoice = InvoiceService.transition_status(
            db, invoice_id, data.new_status,
            user_id=current_user.id,
            reason=data.reason,
            tenant_id=current_user.tenant_id
        )
        return invoice
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{invoice_id}/pod", response_model=InvoiceDetailResponse)
async def upload_pod(
    invoice_id: int,
    data: PODUpload,
    current_user: User = Depends(require_role([RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Upload Proof of Delivery for an invoice (supplier only)."""
    invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id=current_user.tenant_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    supplier = KYCService.get_supplier_by_user(db, current_user.id)
    if not supplier or invoice.supplier_id != supplier.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    try:
        updated = InvoiceService.upload_pod(
            db, invoice_id, data.pod_url,
            user_id=current_user.id,
            tenant_id=current_user.tenant_id
        )
        return updated
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{invoice_id}/payments", response_model=InvoiceDetailResponse)
async def record_payment(
    invoice_id: int,
    data: RecordPaymentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Record a payment against an invoice (supports partial payments)."""
    try:
        invoice, payment = InvoiceService.record_payment(
            db, invoice_id, data.amount,
            payment_mode=data.payment_mode,
            payment_reference=data.payment_reference,
            user_id=current_user.id,
            tenant_id=current_user.tenant_id
        )
        return invoice
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{invoice_id}/payments", response_model=List[InvoicePaymentResponse])
async def get_payment_history(
    invoice_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get payment history for an invoice."""
    try:
        payments = InvoiceService.get_payment_history(
            db, invoice_id, tenant_id=current_user.tenant_id
        )
        return payments
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{invoice_id}/history", response_model=List[StatusHistoryResponse])
async def get_status_history(
    invoice_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get status change history for an invoice."""
    try:
        history = InvoiceService.get_status_history(
            db, invoice_id, tenant_id=current_user.tenant_id
        )
        return history
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{invoice_id}/dispute", response_model=InvoiceDetailResponse)
async def raise_dispute(
    invoice_id: int,
    data: DisputeRaise,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Raise a dispute on an invoice."""
    try:
        invoice = InvoiceService.raise_dispute(
            db, invoice_id, data.reason,
            user_id=current_user.id,
            tenant_id=current_user.tenant_id
        )
        return invoice
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{invoice_id}/resolve-dispute", response_model=InvoiceDetailResponse)
async def resolve_dispute(
    invoice_id: int,
    data: DisputeResolve,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Resolve a dispute on an invoice (admin only)."""
    try:
        invoice = InvoiceService.resolve_dispute(
            db, invoice_id, data.resolution,
            restore_to_status=data.restore_to_status,
            user_id=current_user.id,
            tenant_id=current_user.tenant_id
        )
        return invoice
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{invoice_id}/cancel", response_model=InvoiceDetailResponse)
async def cancel_invoice(
    invoice_id: int,
    data: CancelInvoice,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Cancel an invoice."""
    invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id=current_user.tenant_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    if current_user.role == RoleChecker.SUPPLIER:
        supplier = KYCService.get_supplier_by_user(db, current_user.id)
        if not supplier or invoice.supplier_id != supplier.id:
            raise HTTPException(status_code=403, detail="Access denied")
    elif current_user.role not in [RoleChecker.ADMIN]:
        raise HTTPException(status_code=403, detail="Only supplier or admin can cancel invoices")
    
    try:
        invoice = InvoiceService.cancel_invoice(
            db, invoice_id, data.reason,
            user_id=current_user.id,
            tenant_id=current_user.tenant_id
        )
        return invoice
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{invoice_id}/mark-paid", response_model=InvoiceDetailResponse)
async def mark_invoice_paid(
    invoice_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Mark invoice as paid (admin only)."""
    try:
        invoice = InvoiceService.mark_paid(
            db, invoice_id,
            user_id=current_user.id,
            tenant_id=current_user.tenant_id
        )
        return invoice
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{invoice_id}/mark-defaulted", response_model=InvoiceDetailResponse)
async def mark_invoice_defaulted(
    invoice_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Mark invoice as defaulted (admin only)."""
    try:
        invoice = InvoiceService.mark_defaulted(
            db, invoice_id,
            user_id=current_user.id,
            tenant_id=current_user.tenant_id
        )
        return invoice
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/summary/supplier", response_model=SupplierSummaryResponse)
async def get_supplier_summary(
    current_user: User = Depends(require_role([RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Get invoice summary for current supplier."""
    supplier = KYCService.get_supplier_by_user(db, current_user.id)
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier profile not found")
    
    summary = InvoiceService.get_supplier_summary(
        db, supplier.id, tenant_id=current_user.tenant_id
    )
    return summary


@router.get("/summary/retailer", response_model=RetailerSummaryResponse)
async def get_retailer_summary(
    current_user: User = Depends(require_role([RoleChecker.RETAILER])),
    db: Session = Depends(get_db)
):
    """Get invoice summary for current retailer."""
    retailer = KYCService.get_retailer_by_user(db, current_user.id)
    if not retailer:
        raise HTTPException(status_code=404, detail="Retailer profile not found")
    
    summary = InvoiceService.get_retailer_summary(
        db, retailer.id, tenant_id=current_user.tenant_id
    )
    return summary


@router.post("/admin/check-overdue", response_model=List[InvoiceResponse])
async def check_overdue_invoices(
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Check and mark overdue invoices (admin only)."""
    invoices = InvoiceService.check_and_mark_overdue(
        db, tenant_id=current_user.tenant_id
    )
    return invoices


@router.get("/admin/overdue", response_model=List[InvoiceResponse])
async def get_overdue_invoices(
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get all overdue invoices (admin only)."""
    invoices = InvoiceService.get_overdue_invoices(
        db, tenant_id=current_user.tenant_id
    )
    return invoices
