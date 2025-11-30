from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime


class AuditLogResponse(BaseModel):
    id: int
    user_id: Optional[int] = None
    action: str
    entity_type: Optional[str] = None
    entity_id: Optional[int] = None
    old_value: Optional[Dict[str, Any]] = None
    new_value: Optional[Dict[str, Any]] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class KPIResponse(BaseModel):
    total_retailers: int
    active_retailers: int
    kyc_approved: int
    kyc_pending: int
    total_suppliers: int
    total_gmv: float
    total_invoices: int
    active_invoices: int
    paid_invoices: int
    defaulted_invoices: int
    default_rate: float
    total_exposures: float
    active_exposures: float
    total_guarantees_activated: int
    total_payout_amount: float
    total_loans: int
    active_loans: int


class DashboardStats(BaseModel):
    kpis: KPIResponse
    recent_activity: List[Dict[str, Any]]
    alerts: List[Dict[str, Any]]


class ManualCreditOverride(BaseModel):
    retailer_id: int
    new_limit: float
    reason: str
