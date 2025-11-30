from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime


class PaymentCreate(BaseModel):
    payment_type: str
    reference_id: int
    reference_type: str
    amount: float = Field(..., gt=0)
    payment_method: Optional[str] = "bank_transfer"
    notes: Optional[str] = None


class PaymentCallback(BaseModel):
    external_reference: str
    status: str
    gateway_response: Optional[Dict[str, Any]] = None


class PaymentResponse(BaseModel):
    id: int
    payment_type: str
    reference_id: int
    reference_type: str
    payer_id: Optional[int] = None
    payee_id: Optional[int] = None
    amount: float
    currency: str
    status: str
    payment_method: Optional[str] = None
    external_reference: Optional[str] = None
    notes: Optional[str] = None
    initiated_at: datetime
    completed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class PaymentDetailResponse(PaymentResponse):
    gateway_response: Optional[Dict[str, Any]] = None
    failed_at: Optional[datetime] = None
    failure_reason: Optional[str] = None


class InvoicePayment(BaseModel):
    invoice_id: int
    amount: float = Field(..., gt=0)
    payment_method: str = "bank_transfer"


class PaymentSummary(BaseModel):
    total_payments: int
    total_amount: float
    completed_amount: float
    pending_amount: float
    failed_count: int
