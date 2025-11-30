from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime


class LoanRequestCreate(BaseModel):
    guarantee_event_id: int
    fintech_partner_id: Optional[int] = None


class LoanApproval(BaseModel):
    interest_rate: float = Field(..., ge=0, le=50)
    tenure_months: int = Field(..., ge=1, le=60)
    external_loan_id: Optional[str] = None
    processing_fee: Optional[float] = Field(default=0.0, ge=0)


class LoanDecline(BaseModel):
    reason: str
    decline_code: Optional[str] = None


class LoanRequestResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    invoice_id: int
    guarantee_event_id: int
    retailer_id: int
    fintech_partner_id: Optional[int] = None
    loan_amount: float
    principal_amount: Optional[float] = None
    interest_rate: Optional[float] = None
    processing_fee: Optional[float] = None
    tenure_months: Optional[int] = None
    emi_amount: Optional[float] = None
    status: str
    external_loan_id: Optional[str] = None
    external_reference: Optional[str] = None
    emi_schedule: Optional[List[Dict[str, Any]]] = None
    risk_metadata: Optional[Dict[str, Any]] = None
    co_lender_id: Optional[int] = None
    co_lender_share: Optional[float] = None
    declined_reason: Optional[str] = None
    approved_at: Optional[datetime] = None
    disbursed_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class LoanRepaymentResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    loan_request_id: int
    emi_number: int
    amount_due: float
    principal_component: Optional[float] = None
    interest_component: Optional[float] = None
    amount_paid: float
    due_date: datetime
    paid_date: Optional[datetime] = None
    days_overdue: Optional[int] = None
    status: str
    payment_reference: Optional[str] = None
    payment_mode: Optional[str] = None
    
    class Config:
        from_attributes = True


class RepaymentRecord(BaseModel):
    loan_request_id: int
    emi_number: int
    amount_paid: float
    payment_reference: Optional[str] = None
    payment_mode: Optional[str] = None


class LoanSummary(BaseModel):
    total_loans: int
    pending_approval: int
    approved: int
    declined: int
    active: int
    closed: int = 0
    overdue: int = 0
    total_amount: float
    total_outstanding: float = 0.0


class FintechPartnerConfigCreate(BaseModel):
    partner_id: int
    partner_name: str = Field(..., min_length=1, max_length=200)
    partner_code: Optional[str] = Field(default=None, max_length=50)
    api_base_url: Optional[str] = None
    api_version: str = "v1"
    auth_type: str = Field(default="api_key", pattern="^(api_key|oauth2|basic)$")
    api_key_header: str = "X-API-Key"
    
    webhook_url: Optional[str] = None
    webhook_events: Optional[List[str]] = None
    
    rate_limit_requests: int = Field(default=100, ge=1, le=10000)
    rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    timeout_seconds: int = Field(default=30, ge=5, le=300)
    retry_attempts: int = Field(default=3, ge=0, le=10)
    retry_delay_seconds: int = Field(default=5, ge=1, le=60)
    
    supported_products: Optional[List[str]] = None
    min_loan_amount: float = Field(default=1000.0, ge=0)
    max_loan_amount: float = Field(default=10000000.0, ge=0)
    min_tenure_months: int = Field(default=1, ge=1)
    max_tenure_months: int = Field(default=60, ge=1)
    min_interest_rate: float = Field(default=8.0, ge=0, le=100)
    max_interest_rate: float = Field(default=36.0, ge=0, le=100)
    processing_fee_percent: float = Field(default=2.0, ge=0, le=20)
    
    priority: int = Field(default=1, ge=1)
    is_primary: bool = False
    
    risk_appetite_min_score: int = Field(default=300, ge=0, le=900)
    risk_appetite_max_delinquency: float = Field(default=30.0, ge=0, le=100)
    accepted_entity_types: Optional[List[str]] = None
    excluded_categories: Optional[List[str]] = None


class FintechPartnerConfigUpdate(BaseModel):
    partner_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    partner_code: Optional[str] = Field(default=None, max_length=50)
    api_base_url: Optional[str] = None
    api_version: Optional[str] = None
    auth_type: Optional[str] = None
    api_key_header: Optional[str] = None
    
    webhook_url: Optional[str] = None
    webhook_events: Optional[List[str]] = None
    
    rate_limit_requests: Optional[int] = None
    rate_limit_window_seconds: Optional[int] = None
    timeout_seconds: Optional[int] = None
    retry_attempts: Optional[int] = None
    retry_delay_seconds: Optional[int] = None
    
    supported_products: Optional[List[str]] = None
    min_loan_amount: Optional[float] = None
    max_loan_amount: Optional[float] = None
    min_tenure_months: Optional[int] = None
    max_tenure_months: Optional[int] = None
    min_interest_rate: Optional[float] = None
    max_interest_rate: Optional[float] = None
    processing_fee_percent: Optional[float] = None
    
    priority: Optional[int] = None
    is_primary: Optional[bool] = None
    status: Optional[str] = None
    
    risk_appetite_min_score: Optional[int] = None
    risk_appetite_max_delinquency: Optional[float] = None
    accepted_entity_types: Optional[List[str]] = None
    excluded_categories: Optional[List[str]] = None


class FintechPartnerConfigResponse(BaseModel):
    id: int
    tenant_id: int
    partner_id: int
    partner_name: str
    partner_code: Optional[str] = None
    
    api_base_url: Optional[str] = None
    api_version: str
    auth_type: str
    api_key_header: str
    
    webhook_url: Optional[str] = None
    webhook_events: Optional[List[str]] = None
    
    rate_limit_requests: int
    rate_limit_window_seconds: int
    timeout_seconds: int
    retry_attempts: int
    retry_delay_seconds: int
    
    supported_products: Optional[List[str]] = None
    min_loan_amount: float
    max_loan_amount: float
    min_tenure_months: int
    max_tenure_months: int
    min_interest_rate: float
    max_interest_rate: float
    processing_fee_percent: float
    
    priority: int
    is_primary: bool
    status: str
    
    risk_appetite_min_score: int
    risk_appetite_max_delinquency: float
    accepted_entity_types: Optional[List[str]] = None
    excluded_categories: Optional[List[str]] = None
    
    last_health_check: Optional[datetime] = None
    health_status: str
    
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class PartnerCredentialsUpdate(BaseModel):
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    oauth_client_id: Optional[str] = None
    oauth_client_secret: Optional[str] = None
    webhook_secret: Optional[str] = None


class PartnerAPILogResponse(BaseModel):
    id: int
    tenant_id: int
    partner_config_id: int
    loan_request_id: Optional[int] = None
    endpoint: str
    method: str
    response_status: Optional[int] = None
    response_time_ms: Optional[int] = None
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    retry_count: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class PartnerHealthCheck(BaseModel):
    partner_config_id: int
    status: str
    latency_ms: Optional[int] = None
    error_message: Optional[str] = None
    checked_at: datetime


class RetailerRiskProfile(BaseModel):
    retailer_id: int
    business_name: Optional[str] = None
    business_type: Optional[str] = None
    gst_number: Optional[str] = None
    pan_number: Optional[str] = None
    registered_address: Optional[str] = None
    years_in_business: Optional[int] = None
    kyc_status: Optional[str] = None
    kyc_verified_at: Optional[datetime] = None


class CreditProfile(BaseModel):
    credit_score: Optional[int] = None
    credit_limit: Optional[float] = None
    utilized_limit: Optional[float] = None
    available_limit: Optional[float] = None
    utilization_percentage: Optional[float] = None
    is_blocked: bool = False
    block_reason: Optional[str] = None


class DelinquencyProfile(BaseModel):
    delinquency_score: Optional[float] = None
    severity: Optional[str] = None
    overdue_invoices_count: int = 0
    total_overdue_amount: float = 0.0
    days_past_due_max: int = 0
    default_count: int = 0
    last_default_date: Optional[datetime] = None


class GuaranteeProfile(BaseModel):
    guarantee_event_id: int
    invoice_id: int
    invoice_number: Optional[str] = None
    invoice_amount: float
    payout_amount: float
    default_date: Optional[datetime] = None
    days_overdue: int = 0
    supplier_id: Optional[int] = None
    supplier_name: Optional[str] = None


class PaymentHistory(BaseModel):
    total_invoices_paid: int = 0
    total_amount_paid: float = 0.0
    on_time_payments: int = 0
    late_payments: int = 0
    payment_success_rate: Optional[float] = None
    average_days_to_pay: Optional[float] = None
    last_payment_date: Optional[datetime] = None


class LoanRiskMetadata(BaseModel):
    retailer_profile: RetailerRiskProfile
    credit_profile: CreditProfile
    delinquency_profile: DelinquencyProfile
    guarantee_profile: GuaranteeProfile
    payment_history: PaymentHistory
    risk_score: Optional[float] = None
    risk_grade: Optional[str] = None
    recommendation: Optional[str] = None
    generated_at: datetime


class EnhancedLoanRequestCreate(BaseModel):
    guarantee_event_id: int
    fintech_partner_id: Optional[int] = None
    include_risk_metadata: bool = True


class LoanRequestWithMetadata(LoanRequestResponse):
    risk_metadata_detailed: Optional[LoanRiskMetadata] = None


class WebhookPayloadBase(BaseModel):
    event_type: str
    timestamp: datetime
    external_loan_id: str
    external_reference: Optional[str] = None


class WebhookLoanApproved(WebhookPayloadBase):
    event_type: str = "loan_approved"
    interest_rate: float = Field(..., ge=0, le=100)
    tenure_months: int = Field(..., ge=1, le=120)
    processing_fee: float = Field(default=0.0, ge=0)
    emi_amount: float = Field(..., gt=0)
    disbursement_date: Optional[datetime] = None
    first_emi_date: Optional[datetime] = None
    remarks: Optional[str] = None


class WebhookLoanDeclined(WebhookPayloadBase):
    event_type: str = "loan_declined"
    decline_code: str
    decline_reason: str
    can_reapply: bool = False
    reapply_after_days: Optional[int] = None


class WebhookLoanDisbursed(WebhookPayloadBase):
    event_type: str = "loan_disbursed"
    disbursement_amount: float = Field(..., gt=0)
    disbursement_date: datetime
    disbursement_reference: str
    bank_account_last4: Optional[str] = None


class WebhookEMIPaid(WebhookPayloadBase):
    event_type: str = "emi_paid"
    emi_number: int
    amount_paid: float = Field(..., gt=0)
    payment_date: datetime
    payment_reference: str
    payment_mode: Optional[str] = None


class WebhookLoanClosed(WebhookPayloadBase):
    event_type: str = "loan_closed"
    closure_date: datetime
    closure_type: str
    total_paid: float
    remaining_amount: float = 0.0


class WebhookResponse(BaseModel):
    success: bool
    message: str
    webhook_id: Optional[int] = None
    processed_at: Optional[datetime] = None


class CoLenderCreate(BaseModel):
    name: str
    co_lender_code: str
    partner_config_id: Optional[int] = None
    min_share_percentage: float = Field(default=10.0, ge=0, le=100)
    max_share_percentage: float = Field(default=80.0, ge=0, le=100)
    default_share_percentage: float = Field(default=50.0, ge=0, le=100)
    min_loan_amount: float = Field(default=0, ge=0)
    max_loan_amount: Optional[float] = None
    priority: int = Field(default=1, ge=1)
    preferred_loan_products: Optional[List[str]] = None
    risk_appetite: str = Field(default="medium")


class CoLenderUpdate(BaseModel):
    name: Optional[str] = None
    min_share_percentage: Optional[float] = Field(default=None, ge=0, le=100)
    max_share_percentage: Optional[float] = Field(default=None, ge=0, le=100)
    default_share_percentage: Optional[float] = Field(default=None, ge=0, le=100)
    min_loan_amount: Optional[float] = Field(default=None, ge=0)
    max_loan_amount: Optional[float] = None
    priority: Optional[int] = Field(default=None, ge=1)
    preferred_loan_products: Optional[List[str]] = None
    risk_appetite: Optional[str] = None
    is_active: Optional[int] = None


class CoLenderResponse(BaseModel):
    id: int
    tenant_id: int
    partner_config_id: Optional[int] = None
    name: str
    co_lender_code: str
    min_share_percentage: float
    max_share_percentage: float
    default_share_percentage: float
    min_loan_amount: float
    max_loan_amount: Optional[float] = None
    priority: int
    is_active: int
    preferred_loan_products: Optional[List[str]] = None
    risk_appetite: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class LoanSplitCreate(BaseModel):
    co_lender_id: int
    split_percentage: float = Field(..., gt=0, le=100)
    interest_rate: Optional[float] = None


class LoanSplitResponse(BaseModel):
    id: int
    tenant_id: int
    loan_request_id: int
    co_lender_id: int
    split_percentage: float
    split_amount: float
    interest_rate: Optional[float] = None
    emi_share: Optional[float] = None
    status: str
    external_reference: Optional[str] = None
    disbursed_at: Optional[datetime] = None
    disbursed_amount: Optional[float] = None
    total_collected: float
    last_collection_date: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class CoFinancingArrangement(BaseModel):
    loan_request_id: int
    primary_lender_share: float = Field(..., gt=0, le=100)
    co_lender_splits: List[LoanSplitCreate]
    
    @field_validator('co_lender_splits')
    @classmethod
    def validate_splits(cls, v, info):
        if not v:
            raise ValueError("At least one co-lender split is required")
        return v


class CoFinancingResponse(BaseModel):
    loan_request_id: int
    total_loan_amount: float
    primary_lender_share_percentage: float
    primary_lender_amount: float
    co_lender_splits: List[LoanSplitResponse]
    total_co_lender_percentage: float
    total_co_lender_amount: float

    class Config:
        from_attributes = True


class RepaymentDistributionResponse(BaseModel):
    id: int
    tenant_id: int
    loan_split_id: int
    repayment_id: int
    emi_number: int
    amount_due: float
    amount_paid: float
    principal_share: Optional[float] = None
    interest_share: Optional[float] = None
    status: str
    paid_date: Optional[datetime] = None
    settlement_reference: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class EMIDistributionSummary(BaseModel):
    emi_number: int
    total_emi_amount: float
    primary_lender_share: float
    co_lender_distributions: List[RepaymentDistributionResponse]


class LoanRestructuringCreate(BaseModel):
    restructure_type: str = Field(..., description="Type: tenure_extension, emi_reduction, moratorium, interest_revision")
    reason: Optional[str] = None
    new_tenure_months: Optional[int] = Field(default=None, ge=1, le=120)
    new_interest_rate: Optional[float] = Field(default=None, ge=0, le=50)
    moratorium_months: int = Field(default=0, ge=0, le=12)


class LoanRestructuringResponse(BaseModel):
    id: int
    tenant_id: int
    loan_request_id: int
    restructure_type: str
    reason: Optional[str] = None
    original_tenure_months: int
    new_tenure_months: int
    original_emi_amount: float
    new_emi_amount: float
    original_interest_rate: Optional[float] = None
    new_interest_rate: Optional[float] = None
    remaining_principal: float
    outstanding_amount: float
    moratorium_months: int
    moratorium_end_date: Optional[datetime] = None
    new_emi_schedule: Optional[List[Dict]] = None
    status: str
    approved_at: Optional[datetime] = None
    external_reference: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class PrepaymentCreate(BaseModel):
    prepayment_type: str = Field(..., description="Type: partial, full_settlement")
    prepayment_amount: float = Field(..., gt=0)
    reduce_tenure: bool = Field(default=True, description="If true, reduce tenure; if false, reduce EMI")
    payment_reference: Optional[str] = None


class PrepaymentResponse(BaseModel):
    id: int
    tenant_id: int
    loan_request_id: int
    prepayment_type: str
    prepayment_amount: float
    principal_adjusted: float
    interest_saved: Optional[float] = None
    foreclosure_charges: float
    penalty_charges: float
    remaining_principal_before: float
    remaining_principal_after: float
    remaining_emis_before: int
    remaining_emis_after: Optional[int] = None
    new_emi_amount: Optional[float] = None
    payment_date: datetime
    payment_reference: Optional[str] = None
    status: str
    processed_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ForeclosureQuoteRequest(BaseModel):
    as_of_date: Optional[datetime] = None
    waive_penalty_percentage: float = Field(default=0, ge=0, le=100)


class ForeclosureQuoteResponse(BaseModel):
    loan_request_id: int
    outstanding_principal: float
    outstanding_interest: float
    accrued_interest: float
    foreclosure_charges: float
    penalty_waiver: float
    total_settlement_amount: float
    interest_saved: float
    quote_valid_until: datetime


class ForeclosureCreate(BaseModel):
    payment_reference: Optional[str] = None
    penalty_waiver: float = Field(default=0, ge=0)


class ForeclosureResponse(BaseModel):
    id: int
    tenant_id: int
    loan_request_id: int
    outstanding_principal: float
    outstanding_interest: float
    foreclosure_charges: float
    penalty_waiver: float
    total_settlement_amount: float
    interest_saved: Optional[float] = None
    foreclosure_date: Optional[datetime] = None
    payment_reference: Optional[str] = None
    status: str
    approved_at: Optional[datetime] = None
    noc_generated: int
    noc_reference: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class OverdueEscalationResponse(BaseModel):
    id: int
    tenant_id: int
    loan_request_id: int
    repayment_id: int
    escalation_level: int
    days_overdue: int
    overdue_amount: float
    penalty_amount: float
    total_due: float
    action_type: str
    action_taken: Optional[str] = None
    action_date: datetime
    next_escalation_date: Optional[datetime] = None
    resolved: int
    resolved_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class EscalationConfig(BaseModel):
    level: int
    min_days_overdue: int
    max_days_overdue: int
    action_type: str
    penalty_percentage: float = Field(default=0, ge=0)
    next_escalation_days: int = Field(default=7)
