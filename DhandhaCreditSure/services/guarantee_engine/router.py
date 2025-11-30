from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from core.database import get_db
from core.security import get_current_user, require_role, RoleChecker
from services.auth_service.models import User
from services.kyc_service.service import KYCService
from .schemas import (
    ExposureReserve, ExposureResponse, GuaranteeActivate,
    GuaranteeEventResponse, ExposureSummary, GuaranteePayoutUpdate,
    CreateSettlementRequest, SettlementResponse, InitiatePayoutRequest,
    CompletePayoutRequest, FailPayoutRequest, ReverseSettlementRequest,
    ReversalResponse, CompleteReversalRequest, RecordRecoveryRequest,
    RecoveryResponse, FeeConfigRequest, FeeConfigResponse,
    FeeCalculationRequest, FeeCalculationResponse
)
from .service import GuaranteeEngine

router = APIRouter(prefix="/guarantee", tags=["Guarantee Engine"])


@router.post("/reserve", response_model=ExposureResponse, status_code=status.HTTP_201_CREATED)
async def reserve_exposure(
    data: ExposureReserve,
    current_user: User = Depends(require_role([RoleChecker.SUPPLIER, RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Reserve exposure for an invoice with pessimistic locking (supplier/admin only)."""
    try:
        exposure = GuaranteeEngine.reserve_exposure(
            db, data.invoice_id, tenant_id=current_user.tenant_id
        )
        return exposure
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/release/{invoice_id}", response_model=ExposureResponse)
async def release_exposure(
    invoice_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Release exposure when payment is received with locking (admin only)."""
    try:
        exposure = GuaranteeEngine.release_exposure(
            db, invoice_id, tenant_id=current_user.tenant_id
        )
        return exposure
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/activate", response_model=GuaranteeEventResponse, status_code=status.HTTP_201_CREATED)
async def activate_guarantee(
    data: GuaranteeActivate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Activate guarantee for a defaulted invoice with locking (admin only)."""
    try:
        guarantee_event = GuaranteeEngine.activate_guarantee(
            db, 
            invoice_id=data.invoice_id, 
            tenant_id=current_user.tenant_id,
            notes=data.notes
        )
        return guarantee_event
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/payout/{guarantee_event_id}/initiate", response_model=GuaranteeEventResponse)
async def initiate_payout(
    guarantee_event_id: int,
    data: GuaranteePayoutUpdate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Initiate payout to supplier (admin only)."""
    try:
        guarantee_event = GuaranteeEngine.initiate_payout(db, guarantee_event_id, data.payout_reference)
        return guarantee_event
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/payout/{guarantee_event_id}/complete", response_model=GuaranteeEventResponse)
async def complete_payout(
    guarantee_event_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Mark payout as completed (admin only)."""
    try:
        guarantee_event = GuaranteeEngine.complete_payout(db, guarantee_event_id)
        return guarantee_event
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/exposures/{retailer_id}", response_model=List[ExposureResponse])
async def get_retailer_exposures(
    retailer_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Get all exposures for a retailer (admin/supplier only)."""
    exposures = GuaranteeEngine.get_exposures_by_retailer(db, retailer_id)
    return exposures


@router.get("/exposures/{retailer_id}/summary", response_model=ExposureSummary)
async def get_exposure_summary(
    retailer_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Get exposure summary for a retailer (admin/supplier only)."""
    summary = GuaranteeEngine.get_exposure_summary(db, retailer_id)
    return summary


@router.get("/events", response_model=List[GuaranteeEventResponse])
async def list_guarantee_events(
    status: str = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """List guarantee events (admin/fintech only)."""
    events = GuaranteeEngine.get_guarantee_events(db, status=status, skip=skip, limit=limit)
    return events


@router.get("/events/{guarantee_event_id}", response_model=GuaranteeEventResponse)
async def get_guarantee_event(
    guarantee_event_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Get guarantee event by ID (admin/fintech only)."""
    event = GuaranteeEngine.get_guarantee_event(db, guarantee_event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Guarantee event not found")
    return event


@router.post("/settlements", response_model=SettlementResponse, status_code=status.HTTP_201_CREATED)
async def create_settlement(
    data: CreateSettlementRequest,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a payout settlement with fee calculation (admin only)."""
    try:
        settlement = GuaranteeEngine.create_settlement(
            db=db,
            guarantee_event_id=data.guarantee_event_id,
            tenant_id=current_user.tenant_id,
            payment_method=data.payment_method,
            created_by=current_user.id
        )
        return settlement
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/settlements/{settlement_id}", response_model=SettlementResponse)
async def get_settlement(
    settlement_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Get settlement by ID (admin/fintech only)."""
    settlement = GuaranteeEngine.get_settlement(
        db, settlement_id, tenant_id=current_user.tenant_id
    )
    if not settlement:
        raise HTTPException(status_code=404, detail="Settlement not found")
    return settlement


@router.get("/settlements/by-guarantee/{guarantee_event_id}", response_model=SettlementResponse)
async def get_settlement_by_guarantee(
    guarantee_event_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Get settlement by guarantee event ID (admin/fintech only)."""
    settlement = GuaranteeEngine.get_settlement_by_guarantee(
        db, guarantee_event_id, tenant_id=current_user.tenant_id
    )
    if not settlement:
        raise HTTPException(status_code=404, detail="Settlement not found")
    return settlement


@router.post("/settlements/{settlement_id}/initiate", response_model=SettlementResponse)
async def initiate_settlement_payout(
    settlement_id: int,
    data: InitiatePayoutRequest,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Initiate payout for a settlement (admin only)."""
    try:
        settlement = GuaranteeEngine.initiate_settlement_payout(
            db=db,
            settlement_id=settlement_id,
            tenant_id=current_user.tenant_id,
            bank_reference=data.bank_reference,
            utr_number=data.utr_number
        )
        return settlement
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/settlements/{settlement_id}/complete", response_model=SettlementResponse)
async def complete_settlement_payout(
    settlement_id: int,
    data: CompletePayoutRequest = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Complete payout for a settlement (admin only)."""
    try:
        utr_number = data.utr_number if data else None
        settlement = GuaranteeEngine.complete_settlement_payout(
            db=db,
            settlement_id=settlement_id,
            tenant_id=current_user.tenant_id,
            utr_number=utr_number
        )
        return settlement
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/settlements/{settlement_id}/fail", response_model=SettlementResponse)
async def fail_settlement_payout(
    settlement_id: int,
    data: FailPayoutRequest,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Mark settlement payout as failed (admin only)."""
    try:
        settlement = GuaranteeEngine.fail_settlement_payout(
            db=db,
            settlement_id=settlement_id,
            tenant_id=current_user.tenant_id,
            failure_reason=data.failure_reason
        )
        return settlement
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/settlements/{settlement_id}/reverse", response_model=ReversalResponse, status_code=status.HTTP_201_CREATED)
async def reverse_settlement(
    settlement_id: int,
    data: ReverseSettlementRequest,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Reverse a completed settlement (admin only)."""
    try:
        reversal = GuaranteeEngine.reverse_settlement(
            db=db,
            settlement_id=settlement_id,
            tenant_id=current_user.tenant_id,
            reason=data.reason,
            reversal_type=data.reversal_type,
            reversal_amount=data.reversal_amount,
            initiated_by=current_user.id
        )
        return reversal
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/reversals", response_model=List[ReversalResponse])
async def list_reversals(
    settlement_id: int = None,
    guarantee_event_id: int = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List reversals with optional filters (admin only)."""
    reversals = GuaranteeEngine.get_reversals(
        db=db,
        settlement_id=settlement_id,
        guarantee_event_id=guarantee_event_id,
        tenant_id=current_user.tenant_id
    )
    return reversals


@router.post("/reversals/{reversal_id}/complete", response_model=ReversalResponse)
async def complete_reversal(
    reversal_id: int,
    data: CompleteReversalRequest = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Complete a pending reversal (admin only)."""
    try:
        bank_reference = data.bank_reference if data else None
        reversal = GuaranteeEngine.complete_reversal(
            db=db,
            reversal_id=reversal_id,
            tenant_id=current_user.tenant_id,
            bank_reference=bank_reference,
            approved_by=current_user.id
        )
        return reversal
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/recoveries", response_model=RecoveryResponse, status_code=status.HTTP_201_CREATED)
async def record_recovery(
    data: RecordRecoveryRequest,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Record a recovery for a defaulted guarantee (admin only)."""
    try:
        recovery = GuaranteeEngine.record_recovery(
            db=db,
            guarantee_event_id=data.guarantee_event_id,
            tenant_id=current_user.tenant_id,
            amount=data.amount,
            recovery_type=data.recovery_type,
            payment_reference=data.payment_reference,
            notes=data.notes,
            created_by=current_user.id
        )
        return recovery
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/recoveries/{guarantee_event_id}", response_model=List[RecoveryResponse])
async def get_recoveries(
    guarantee_event_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Get recovery records for a guarantee event (admin/fintech only)."""
    recoveries = GuaranteeEngine.get_recoveries(
        db=db,
        guarantee_event_id=guarantee_event_id,
        tenant_id=current_user.tenant_id
    )
    return recoveries


@router.post("/fees/configure", response_model=FeeConfigResponse, status_code=status.HTTP_201_CREATED)
async def configure_fees(
    data: FeeConfigRequest,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Configure fee rates for a tenant or supplier (admin only)."""
    try:
        config = GuaranteeEngine.configure_fees(
            db=db,
            tenant_id=current_user.tenant_id,
            supplier_id=data.supplier_id,
            platform_fee_pct=data.platform_fee_pct,
            processing_fee_pct=data.processing_fee_pct,
            gst_pct=data.gst_pct,
            min_platform_fee=data.min_platform_fee,
            max_platform_fee=data.max_platform_fee
        )
        return config
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/fees/calculate", response_model=FeeCalculationResponse)
async def calculate_fees(
    data: FeeCalculationRequest,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Calculate fees for a given gross amount (admin/supplier only)."""
    fee_config = GuaranteeEngine.get_fee_config(
        db, current_user.tenant_id, data.supplier_id
    )
    fees = GuaranteeEngine.calculate_fees(data.gross_amount, fee_config)
    return fees
