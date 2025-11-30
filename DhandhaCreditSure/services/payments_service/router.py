from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from core.database import get_db
from core.security import get_current_user, require_role, RoleChecker
from services.auth_service.models import User
from services.kyc_service.service import KYCService
from .schemas import (
    PaymentCreate, PaymentCallback, PaymentResponse, 
    PaymentDetailResponse, InvoicePayment, PaymentSummary
)
from .service import PaymentsService

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("/invoice", response_model=PaymentDetailResponse, status_code=status.HTTP_201_CREATED)
async def pay_invoice(
    data: InvoicePayment,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Pay an invoice (retailer only)."""
    if current_user.role != RoleChecker.RETAILER:
        raise HTTPException(status_code=403, detail="Only retailers can pay invoices")
    
    try:
        payment = PaymentsService.process_invoice_payment(
            db, data.invoice_id, data.amount, current_user.id
        )
        return payment
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/supplier-payout", response_model=PaymentDetailResponse, status_code=status.HTTP_201_CREATED)
async def process_supplier_payout(
    supplier_id: int,
    amount: float,
    reference_id: int,
    reference_type: str = "guarantee_event",
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Process payout to supplier (admin only)."""
    try:
        payment = PaymentsService.process_supplier_payout(
            db, supplier_id, amount, reference_id, reference_type
        )
        return payment
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/callback", response_model=PaymentDetailResponse)
async def payment_callback(
    data: PaymentCallback,
    db: Session = Depends(get_db)
):
    """Handle payment gateway callback (webhook)."""
    try:
        payment = PaymentsService.handle_callback(
            db, data.external_reference, data.status, data.gateway_response
        )
        return payment
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=List[PaymentResponse])
async def list_payments(
    payment_type: str = None,
    status: str = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List all payments (admin only)."""
    payments = PaymentsService.get_payments(
        db, payment_type=payment_type, status=status, skip=skip, limit=limit
    )
    return payments


@router.get("/summary", response_model=PaymentSummary)
async def get_payment_summary(
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get payment summary (admin only)."""
    summary = PaymentsService.get_payment_summary(db)
    return summary


@router.get("/{payment_id}", response_model=PaymentDetailResponse)
async def get_payment(
    payment_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get payment by ID (admin only)."""
    payment = PaymentsService.get_payment(db, payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment
