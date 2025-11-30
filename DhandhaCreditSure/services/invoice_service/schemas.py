from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, date


class InvoiceCreate(BaseModel):
    retailer_id: int
    amount: float = Field(..., gt=0)
    tax_amount: float = Field(default=0.0, ge=0)
    payment_mode: str = "platform_credit"
    due_date: datetime
    description: Optional[str] = None
    items: Optional[str] = None
    hsn_codes: Optional[List[str]] = None
    tax_breakdown: Optional[Dict[str, float]] = None
    place_of_supply: Optional[str] = None
    is_igst: int = 0


class InvoiceUpdate(BaseModel):
    amount: Optional[float] = Field(None, gt=0)
    tax_amount: Optional[float] = Field(None, ge=0)
    due_date: Optional[datetime] = None
    description: Optional[str] = None
    status: Optional[str] = None


class PODUpload(BaseModel):
    pod_url: str


class StatusTransition(BaseModel):
    new_status: str
    reason: Optional[str] = None


class DisputeRaise(BaseModel):
    reason: str


class DisputeResolve(BaseModel):
    resolution: str
    restore_to_status: Optional[str] = None


class RecordPaymentRequest(BaseModel):
    amount: float = Field(..., gt=0)
    payment_mode: Optional[str] = None
    payment_reference: Optional[str] = None


class CancelInvoice(BaseModel):
    reason: str


class InvoiceResponse(BaseModel):
    id: int
    invoice_number: str
    supplier_id: int
    retailer_id: int
    amount: float
    tax_amount: float
    total_amount: float
    amount_paid: Optional[float] = 0.0
    amount_due: Optional[float] = None
    payment_mode: str
    status: str
    previous_status: Optional[str] = None
    due_date: datetime
    issue_date: Optional[datetime] = None
    dispatch_date: Optional[datetime] = None
    paid_date: Optional[datetime] = None
    pod_url: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class InvoiceDetailResponse(InvoiceResponse):
    pod_uploaded_at: Optional[datetime] = None
    description: Optional[str] = None
    items: Optional[str] = None
    dispute_reason: Optional[str] = None
    dispute_raised_at: Optional[datetime] = None
    dispute_resolved_at: Optional[datetime] = None
    hsn_codes: Optional[List[str]] = None
    tax_breakdown: Optional[Dict[str, float]] = None
    place_of_supply: Optional[str] = None
    is_igst: int = 0
    closed_date: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class InvoicePaymentResponse(BaseModel):
    id: int
    invoice_id: int
    payment_id: Optional[int] = None
    amount: float
    payment_date: datetime
    payment_mode: Optional[str] = None
    payment_reference: Optional[str] = None
    receipt_number: Optional[str] = None
    notes: Optional[str] = None
    reconciled: int = 0
    reconciled_at: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class StatusHistoryResponse(BaseModel):
    id: int
    invoice_id: int
    old_status: Optional[str] = None
    new_status: str
    changed_by: Optional[int] = None
    reason: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class TransitionInfoResponse(BaseModel):
    current_status: str
    valid_transitions: List[str]


class InvoicePayment(BaseModel):
    invoice_id: int
    amount: float = Field(..., gt=0)
    payment_reference: Optional[str] = None


class InvoiceListFilter(BaseModel):
    supplier_id: Optional[int] = None
    retailer_id: Optional[int] = None
    status: Optional[str] = None
    payment_mode: Optional[str] = None
    from_date: Optional[date] = None
    to_date: Optional[date] = None


class SupplierSummaryResponse(BaseModel):
    total_invoices: int
    total_amount: float
    pending_amount: float
    partially_paid_amount: float
    paid_amount: float
    defaulted_amount: float
    disputed_amount: float
    status_counts: Dict[str, int]


class RetailerSummaryResponse(BaseModel):
    total_invoices: int
    total_amount: float
    outstanding_amount: float
    paid_amount: float
    overdue_amount: float
