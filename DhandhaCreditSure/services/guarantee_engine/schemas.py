from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime


class ExposureReserve(BaseModel):
    invoice_id: int


class ExposureResponse(BaseModel):
    id: int
    invoice_id: int
    retailer_id: int
    supplier_id: int
    amount_reserved: float
    status: str
    reserved_at: datetime
    released_at: Optional[datetime] = None
    activated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class GuaranteeActivate(BaseModel):
    invoice_id: int
    notes: Optional[str] = None


class GuaranteeEventResponse(BaseModel):
    id: int
    exposure_id: int
    invoice_id: int
    retailer_id: int
    supplier_id: int
    payout_amount: float
    fee_amount: Optional[float] = 0.0
    net_payout: Optional[float] = None
    status: str
    payout_reference: Optional[str] = None
    payout_initiated_at: Optional[datetime] = None
    payout_completed_at: Optional[datetime] = None
    recovery_amount: float
    notes: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class ExposureSummary(BaseModel):
    retailer_id: int
    total_exposures: int
    total_reserved: float
    active_exposures: int
    activated_count: int


class GuaranteePayoutUpdate(BaseModel):
    payout_reference: str
    status: str


class CreateSettlementRequest(BaseModel):
    guarantee_event_id: int
    payment_method: Optional[str] = None


class InitiatePayoutRequest(BaseModel):
    bank_reference: Optional[str] = None
    utr_number: Optional[str] = None


class CompletePayoutRequest(BaseModel):
    utr_number: Optional[str] = None


class FailPayoutRequest(BaseModel):
    failure_reason: str


class SettlementResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    guarantee_event_id: int
    invoice_id: int
    supplier_id: int
    gross_amount: float
    platform_fee: float
    processing_fee: float
    gst_amount: float
    other_fees: float
    total_fees: float
    net_payout: float
    fee_breakdown: Optional[Dict[str, Any]] = None
    payment_method: Optional[str] = None
    bank_reference: Optional[str] = None
    utr_number: Optional[str] = None
    status: str
    initiated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    failed_at: Optional[datetime] = None
    failure_reason: Optional[str] = None
    retry_count: int = 0
    reversed_at: Optional[datetime] = None
    reversal_reason: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class ReverseSettlementRequest(BaseModel):
    reason: str
    reversal_type: str = "full"
    reversal_amount: Optional[float] = None


class ReversalResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    settlement_id: int
    guarantee_event_id: int
    original_amount: float
    reversal_amount: float
    reason: str
    reversal_type: str
    bank_reference: Optional[str] = None
    status: str
    initiated_at: datetime
    completed_at: Optional[datetime] = None
    initiated_by: Optional[int] = None
    approved_by: Optional[int] = None
    
    class Config:
        from_attributes = True


class CompleteReversalRequest(BaseModel):
    bank_reference: Optional[str] = None


class RecordRecoveryRequest(BaseModel):
    guarantee_event_id: int
    amount: float
    recovery_type: str = "retailer_payment"
    payment_reference: Optional[str] = None
    notes: Optional[str] = None


class RecoveryResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    guarantee_event_id: int
    invoice_id: int
    retailer_id: int
    recovery_type: str
    amount: float
    payment_reference: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class FeeConfigRequest(BaseModel):
    supplier_id: Optional[int] = None
    platform_fee_pct: Optional[float] = None
    processing_fee_pct: Optional[float] = None
    gst_pct: Optional[float] = None
    min_platform_fee: Optional[float] = None
    max_platform_fee: Optional[float] = None


class FeeConfigResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    supplier_id: Optional[int] = None
    platform_fee_pct: float
    processing_fee_pct: float
    gst_pct: float
    min_platform_fee: float
    max_platform_fee: Optional[float] = None
    is_active: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class FeeCalculationRequest(BaseModel):
    gross_amount: float
    supplier_id: Optional[int] = None


class FeeCalculationResponse(BaseModel):
    gross_amount: float
    platform_fee: float
    processing_fee: float
    gst_amount: float
    total_fees: float
    net_payout: float
    fee_breakdown: Dict[str, float]
