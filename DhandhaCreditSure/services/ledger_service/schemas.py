from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
from decimal import Decimal


class AccountCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=20)
    name: str = Field(..., min_length=1, max_length=255)
    account_type: str = Field(..., pattern="^(asset|liability|equity|revenue|expense)$")
    parent_id: Optional[int] = None
    description: Optional[str] = None
    opening_balance: Decimal = Decimal("0.00")


class AccountResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    code: str
    name: str
    account_type: str
    parent_id: Optional[int] = None
    description: Optional[str] = None
    is_active: bool
    opening_balance: Decimal
    current_balance: Decimal
    created_at: datetime
    
    class Config:
        from_attributes = True


class JournalEntryCreate(BaseModel):
    account_id: int
    entry_type: str = Field(..., pattern="^(debit|credit)$")
    amount: Decimal = Field(..., gt=0)
    description: Optional[str] = None


class JournalCreate(BaseModel):
    journal_date: datetime
    description: Optional[str] = None
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None
    entries: List[JournalEntryCreate]


class JournalEntryResponse(BaseModel):
    id: int
    journal_id: int
    account_id: int
    entry_type: str
    amount: Decimal
    description: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class JournalResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    journal_number: str
    journal_date: datetime
    description: Optional[str] = None
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None
    status: str
    total_debit: Decimal
    total_credit: Decimal
    created_at: datetime
    entries: List[JournalEntryResponse] = []
    
    class Config:
        from_attributes = True


class LedgerEntryCreate(BaseModel):
    event_type: str
    entity_type: str
    entity_id: int
    action: str
    amount: Optional[str] = None
    currency: str = "INR"
    payload: Optional[Dict[str, Any]] = None
    actor_id: Optional[int] = None
    actor_type: Optional[str] = None


class LedgerEntryResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    event_type: str
    entity_type: str
    entity_id: int
    action: str
    amount: Optional[str] = None
    currency: str
    payload: Optional[Dict[str, Any]] = None
    actor_id: Optional[int] = None
    actor_type: Optional[str] = None
    journal_id: Optional[int] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class LedgerQuery(BaseModel):
    event_type: Optional[str] = None
    entity_type: Optional[str] = None
    entity_id: Optional[int] = None
    from_date: Optional[datetime] = None
    to_date: Optional[datetime] = None
    limit: int = 100
    offset: int = 0


class LedgerSummary(BaseModel):
    total_entries: int
    entries_by_type: Dict[str, int]
    entries_by_entity: Dict[str, int]


class PartyBalanceResponse(BaseModel):
    id: int
    party_type: str
    party_id: int
    opening_balance: Decimal
    current_balance: Decimal
    bucket_0_30: Decimal
    bucket_31_60: Decimal
    bucket_61_90: Decimal
    bucket_90_plus: Decimal
    last_payment_date: Optional[datetime] = None
    last_invoice_date: Optional[datetime] = None
    credit_limit: Decimal
    credit_utilized: Decimal
    
    class Config:
        from_attributes = True


class AgingReport(BaseModel):
    party_type: str
    total_outstanding: Decimal
    bucket_0_30: Decimal
    bucket_31_60: Decimal
    bucket_61_90: Decimal
    bucket_90_plus: Decimal
    parties: List[PartyBalanceResponse]


class TaxComponentCreate(BaseModel):
    name: str
    code: str
    rate: Decimal = Field(..., ge=0, le=100)
    description: Optional[str] = None


class TaxComponentResponse(BaseModel):
    id: int
    name: str
    code: str
    rate: Decimal
    description: Optional[str] = None
    is_active: bool
    
    class Config:
        from_attributes = True


class InvoiceSequenceCreate(BaseModel):
    supplier_id: int
    prefix: Optional[str] = None
    suffix: Optional[str] = None
    padding_length: int = 5
    fiscal_year: Optional[str] = None
    reset_on_fiscal_year: bool = True


class InvoiceSequenceResponse(BaseModel):
    id: int
    supplier_id: int
    prefix: Optional[str] = None
    suffix: Optional[str] = None
    current_number: int
    padding_length: int
    fiscal_year: Optional[str] = None
    reset_on_fiscal_year: bool
    
    class Config:
        from_attributes = True


class SyncQueueCreate(BaseModel):
    entity_type: str
    operation: str
    payload: Dict[str, Any]
    client_timestamp: datetime
    device_id: Optional[str] = None


class SyncQueueResponse(BaseModel):
    id: int
    entity_type: str
    operation: str
    payload: Dict[str, Any]
    client_timestamp: datetime
    server_timestamp: datetime
    status: str
    error_message: Optional[str] = None
    conflict_resolution: Optional[str] = None
    
    class Config:
        from_attributes = True


class GSTR1Export(BaseModel):
    gstin: str
    fp: str
    b2b: List[Dict[str, Any]]
    b2cs: List[Dict[str, Any]]
    hsn: Dict[str, Any]


class ExportRequest(BaseModel):
    format: str = Field(..., pattern="^(csv|excel|json)$")
    entity_type: str
    from_date: Optional[datetime] = None
    to_date: Optional[datetime] = None
    filters: Optional[Dict[str, Any]] = None


class ExportResponse(BaseModel):
    filename: str
    content_type: str
    data: Any
