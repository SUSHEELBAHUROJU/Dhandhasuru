from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey, Text, JSON, Boolean
from sqlalchemy.sql import func
from core.database import Base
import enum


class LoanStatus(str, enum.Enum):
    REQUESTED = "requested"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    DECLINED = "declined"
    DISBURSED = "disbursed"
    ACTIVE = "active"
    OVERDUE = "overdue"
    DEFAULT = "default"
    CLOSED = "closed"


class PartnerStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING_VERIFICATION = "pending_verification"


class LoanProductType(str, enum.Enum):
    TERM_LOAN = "term_loan"
    OVERDRAFT = "overdraft"
    INVOICE_FINANCING = "invoice_financing"
    WORKING_CAPITAL = "working_capital"
    BNPL = "bnpl"


class WebhookEventType(str, enum.Enum):
    LOAN_APPROVED = "loan_approved"
    LOAN_DECLINED = "loan_declined"
    LOAN_DISBURSED = "loan_disbursed"
    EMI_DUE = "emi_due"
    EMI_PAID = "emi_paid"
    EMI_OVERDUE = "emi_overdue"
    LOAN_CLOSED = "loan_closed"
    LOAN_RESTRUCTURED = "loan_restructured"


class FintechPartnerConfig(Base):
    """Configuration for fintech/NBFC partners."""
    __tablename__ = "fintech_partner_configs"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    partner_id = Column(Integer, nullable=False, index=True)
    partner_name = Column(String(200), nullable=False, default="Unknown Partner")
    partner_code = Column(String(50), nullable=True, index=True)
    
    api_base_url = Column(String(500), nullable=True)
    api_version = Column(String(20), default="v1")
    auth_type = Column(String(30), default="api_key")
    api_key_header = Column(String(100), default="X-API-Key")
    api_key_encrypted = Column(Text, nullable=True)
    api_secret_encrypted = Column(Text, nullable=True)
    oauth_token_url = Column(String(500), nullable=True)
    oauth_client_id = Column(String(200), nullable=True)
    oauth_client_secret_encrypted = Column(Text, nullable=True)
    
    webhook_secret = Column(String(200), nullable=True)
    webhook_url = Column(String(500), nullable=True)
    webhook_events = Column(JSON, nullable=True)
    
    rate_limit_requests = Column(Integer, default=100)
    rate_limit_window_seconds = Column(Integer, default=60)
    timeout_seconds = Column(Integer, default=30)
    retry_attempts = Column(Integer, default=3)
    retry_delay_seconds = Column(Integer, default=5)
    
    supported_products = Column(JSON, nullable=True)
    min_loan_amount = Column(Float, default=1000.0)
    max_loan_amount = Column(Float, default=10000000.0)
    min_tenure_months = Column(Integer, default=1)
    max_tenure_months = Column(Integer, default=60)
    min_interest_rate = Column(Float, default=8.0)
    max_interest_rate = Column(Float, default=36.0)
    processing_fee_percent = Column(Float, default=2.0)
    
    priority = Column(Integer, default=1)
    is_primary = Column(Boolean, default=False)
    status = Column(String(30), default=PartnerStatus.PENDING_VERIFICATION.value)
    
    risk_appetite_min_score = Column(Integer, default=300)
    risk_appetite_max_delinquency = Column(Float, default=30.0)
    accepted_entity_types = Column(JSON, nullable=True)
    excluded_categories = Column(JSON, nullable=True)
    
    last_health_check = Column(DateTime(timezone=True), nullable=True)
    health_status = Column(String(20), default="unknown")
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    def __repr__(self):
        return f"<FintechPartnerConfig(id={self.id}, partner_id={self.partner_id}, status={self.status})>"


class PartnerRateLimit(Base):
    """Tracks API rate limits per partner."""
    __tablename__ = "partner_rate_limits"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    partner_config_id = Column(Integer, ForeignKey("fintech_partner_configs.id"), nullable=False, index=True)
    window_start = Column(DateTime(timezone=True), nullable=False)
    request_count = Column(Integer, default=0)
    last_request_at = Column(DateTime(timezone=True), nullable=True)
    
    def __repr__(self):
        return f"<PartnerRateLimit(id={self.id}, config_id={self.partner_config_id}, count={self.request_count})>"


class PartnerAPILog(Base):
    """Logs API calls to fintech partners."""
    __tablename__ = "partner_api_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    partner_config_id = Column(Integer, ForeignKey("fintech_partner_configs.id"), nullable=False, index=True)
    loan_request_id = Column(Integer, ForeignKey("loan_requests.id"), nullable=True, index=True)
    
    endpoint = Column(String(500), nullable=False)
    method = Column(String(10), nullable=False)
    request_payload = Column(JSON, nullable=True)
    request_headers = Column(JSON, nullable=True)
    
    response_status = Column(Integer, nullable=True)
    response_body = Column(Text, nullable=True)
    response_time_ms = Column(Integer, nullable=True)
    
    error_type = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<PartnerAPILog(id={self.id}, endpoint={self.endpoint}, status={self.response_status})>"


class LoanRequest(Base):
    __tablename__ = "loan_requests"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False, index=True)
    guarantee_event_id = Column(Integer, ForeignKey("guarantee_events.id"), nullable=False, index=True)
    retailer_id = Column(Integer, ForeignKey("retailers.id"), nullable=False, index=True)
    fintech_partner_id = Column(Integer, ForeignKey("fintech_partners.id"), nullable=True)
    loan_amount = Column(Float, nullable=False)
    principal_amount = Column(Float, nullable=True)
    interest_rate = Column(Float, nullable=True)
    processing_fee = Column(Float, default=0.0)
    tenure_months = Column(Integer, nullable=True)
    emi_amount = Column(Float, nullable=True)
    status = Column(String(30), default=LoanStatus.REQUESTED.value)
    external_loan_id = Column(String(100), nullable=True)
    external_reference = Column(String(200), nullable=True)
    emi_schedule = Column(JSON, nullable=True)
    risk_metadata = Column(JSON, nullable=True)
    co_lender_id = Column(Integer, nullable=True)
    co_lender_share = Column(Float, default=0.0)
    declined_reason = Column(Text, nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    disbursed_at = Column(DateTime(timezone=True), nullable=True)
    closed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<LoanRequest(id={self.id}, invoice_id={self.invoice_id}, status={self.status})>"


class LoanRepayment(Base):
    __tablename__ = "loan_repayments"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    loan_request_id = Column(Integer, ForeignKey("loan_requests.id"), nullable=False, index=True)
    emi_number = Column(Integer, nullable=False)
    amount_due = Column(Float, nullable=False)
    principal_component = Column(Float, nullable=True)
    interest_component = Column(Float, nullable=True)
    amount_paid = Column(Float, default=0.0)
    due_date = Column(DateTime(timezone=True), nullable=False)
    paid_date = Column(DateTime(timezone=True), nullable=True)
    days_overdue = Column(Integer, default=0)
    status = Column(String(20), default="pending")
    payment_reference = Column(String(100), nullable=True)
    payment_mode = Column(String(30), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<LoanRepayment(id={self.id}, loan_id={self.loan_request_id}, emi={self.emi_number})>"


class CoLender(Base):
    """Model for co-lending partner configuration."""
    __tablename__ = "co_lenders"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    partner_config_id = Column(Integer, ForeignKey("fintech_partner_configs.id"), nullable=True)
    name = Column(String(255), nullable=False)
    co_lender_code = Column(String(100), nullable=False)
    
    min_share_percentage = Column(Float, default=10.0)
    max_share_percentage = Column(Float, default=80.0)
    default_share_percentage = Column(Float, default=50.0)
    
    min_loan_amount = Column(Float, default=0)
    max_loan_amount = Column(Float, nullable=True)
    
    priority = Column(Integer, default=1)
    is_active = Column(Integer, default=1)
    
    preferred_loan_products = Column(JSON, nullable=True)
    risk_appetite = Column(String(50), default="medium")
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<CoLender(id={self.id}, name={self.name}, share={self.default_share_percentage}%)>"


class CoLenderLoanSplit(Base):
    """Model for loan splits between primary lender and co-lenders."""
    __tablename__ = "co_lender_loan_splits"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    loan_request_id = Column(Integer, ForeignKey("loan_requests.id"), nullable=False)
    co_lender_id = Column(Integer, ForeignKey("co_lenders.id"), nullable=False)
    
    split_percentage = Column(Float, nullable=False)
    split_amount = Column(Float, nullable=False)
    
    interest_rate = Column(Float, nullable=True)
    emi_share = Column(Float, nullable=True)
    
    status = Column(String(50), default="pending")
    external_reference = Column(String(255), nullable=True)
    
    disbursed_at = Column(DateTime(timezone=True), nullable=True)
    disbursed_amount = Column(Float, nullable=True)
    
    total_collected = Column(Float, default=0.0)
    last_collection_date = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<CoLenderLoanSplit(id={self.id}, loan={self.loan_request_id}, share={self.split_percentage}%)>"


class CoLenderRepaymentDistribution(Base):
    """Model for distributing EMI payments among co-lenders."""
    __tablename__ = "co_lender_repayment_distributions"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    loan_split_id = Column(Integer, ForeignKey("co_lender_loan_splits.id"), nullable=False)
    repayment_id = Column(Integer, ForeignKey("loan_repayments.id"), nullable=False)
    
    emi_number = Column(Integer, nullable=False)
    amount_due = Column(Float, nullable=False)
    amount_paid = Column(Float, default=0.0)
    
    principal_share = Column(Float, nullable=True)
    interest_share = Column(Float, nullable=True)
    
    status = Column(String(50), default="pending")
    paid_date = Column(DateTime(timezone=True), nullable=True)
    settlement_reference = Column(String(255), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<CoLenderRepaymentDistribution(id={self.id}, emi={self.emi_number}, amount={self.amount_due})>"


class LoanRestructuring(Base):
    """Model for loan restructuring/rescheduling."""
    __tablename__ = "loan_restructurings"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    loan_request_id = Column(Integer, ForeignKey("loan_requests.id"), nullable=False)
    
    restructure_type = Column(String(50), nullable=False)
    reason = Column(Text, nullable=True)
    
    original_tenure_months = Column(Integer, nullable=False)
    new_tenure_months = Column(Integer, nullable=False)
    original_emi_amount = Column(Float, nullable=False)
    new_emi_amount = Column(Float, nullable=False)
    original_interest_rate = Column(Float, nullable=True)
    new_interest_rate = Column(Float, nullable=True)
    
    remaining_principal = Column(Float, nullable=False)
    outstanding_amount = Column(Float, nullable=False)
    
    moratorium_months = Column(Integer, default=0)
    moratorium_end_date = Column(DateTime(timezone=True), nullable=True)
    
    new_emi_schedule = Column(JSON, nullable=True)
    
    status = Column(String(30), default="pending")
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    
    external_reference = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<LoanRestructuring(id={self.id}, loan={self.loan_request_id}, type={self.restructure_type})>"


class LoanPrepayment(Base):
    """Model for loan prepayments."""
    __tablename__ = "loan_prepayments"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    loan_request_id = Column(Integer, ForeignKey("loan_requests.id"), nullable=False)
    
    prepayment_type = Column(String(30), nullable=False)
    
    prepayment_amount = Column(Float, nullable=False)
    principal_adjusted = Column(Float, nullable=False)
    interest_saved = Column(Float, nullable=True)
    foreclosure_charges = Column(Float, default=0.0)
    penalty_charges = Column(Float, default=0.0)
    
    remaining_principal_before = Column(Float, nullable=False)
    remaining_principal_after = Column(Float, nullable=False)
    
    remaining_emis_before = Column(Integer, nullable=False)
    remaining_emis_after = Column(Integer, nullable=True)
    new_emi_amount = Column(Float, nullable=True)
    
    payment_date = Column(DateTime(timezone=True), nullable=False)
    payment_reference = Column(String(255), nullable=True)
    
    status = Column(String(30), default="pending")
    processed_at = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<LoanPrepayment(id={self.id}, loan={self.loan_request_id}, amount={self.prepayment_amount})>"


class LoanForeclosure(Base):
    """Model for loan foreclosure/settlement."""
    __tablename__ = "loan_foreclosures"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    loan_request_id = Column(Integer, ForeignKey("loan_requests.id"), nullable=False)
    
    outstanding_principal = Column(Float, nullable=False)
    outstanding_interest = Column(Float, nullable=False)
    foreclosure_charges = Column(Float, default=0.0)
    penalty_waiver = Column(Float, default=0.0)
    
    total_settlement_amount = Column(Float, nullable=False)
    interest_saved = Column(Float, nullable=True)
    
    foreclosure_date = Column(DateTime(timezone=True), nullable=True)
    payment_reference = Column(String(255), nullable=True)
    
    status = Column(String(30), default="pending")
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    
    noc_generated = Column(Integer, default=0)
    noc_reference = Column(String(255), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<LoanForeclosure(id={self.id}, loan={self.loan_request_id}, amount={self.total_settlement_amount})>"


class OverdueEscalation(Base):
    """Model for tracking overdue EMI escalations."""
    __tablename__ = "overdue_escalations"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    loan_request_id = Column(Integer, ForeignKey("loan_requests.id"), nullable=False)
    repayment_id = Column(Integer, ForeignKey("loan_repayments.id"), nullable=False)
    
    escalation_level = Column(Integer, default=1)
    days_overdue = Column(Integer, nullable=False)
    
    overdue_amount = Column(Float, nullable=False)
    penalty_amount = Column(Float, default=0.0)
    total_due = Column(Float, nullable=False)
    
    action_type = Column(String(50), nullable=False)
    action_taken = Column(Text, nullable=True)
    action_date = Column(DateTime(timezone=True), server_default=func.now())
    
    next_escalation_date = Column(DateTime(timezone=True), nullable=True)
    resolved = Column(Integer, default=0)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<OverdueEscalation(id={self.id}, loan={self.loan_request_id}, level={self.escalation_level})>"


class FintechWebhookLog(Base):
    """Tracks webhook calls from fintech partners."""
    __tablename__ = "fintech_webhook_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    partner_id = Column(Integer, ForeignKey("fintech_partners.id"), nullable=True, index=True)
    event_type = Column(String(50), nullable=False)
    payload = Column(JSON, nullable=True)
    response_status = Column(Integer, nullable=True)
    response_body = Column(Text, nullable=True)
    processed = Column(Integer, default=0)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<FintechWebhookLog(id={self.id}, event={self.event_type})>"
