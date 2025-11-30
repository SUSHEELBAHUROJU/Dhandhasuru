from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey, String, JSON, Boolean, Text
from sqlalchemy.sql import func
import enum
from core.database import Base


class BlockType(str, enum.Enum):
    SOFT = "soft"
    HARD = "hard"


class BlockStatus(str, enum.Enum):
    ACTIVE = "active"
    OVERRIDDEN = "overridden"
    EXPIRED = "expired"
    REMOVED = "removed"


class EntityType(str, enum.Enum):
    RETAILER = "retailer"
    SUPPLIER = "supplier"


class RuleConditionType(str, enum.Enum):
    CREDIT_UTILIZATION_PCT = "credit_utilization_pct"
    DELINQUENCY_SCORE = "delinquency_score"
    OVERDUE_INVOICES_COUNT = "overdue_invoices_count"
    OVERDUE_AMOUNT = "overdue_amount"
    DAYS_SINCE_LAST_PAYMENT = "days_since_last_payment"
    KYC_STATUS = "kyc_status"
    CREDIT_SCORE = "credit_score"
    DEFAULT_COUNT = "default_count"


class RuleOperator(str, enum.Enum):
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    EQ = "eq"
    NEQ = "neq"
    IN = "in"
    NOT_IN = "not_in"


class CreditLimit(Base):
    __tablename__ = "credit_limits"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    retailer_id = Column(Integer, ForeignKey("retailers.id"), nullable=False, index=True)
    limit_total = Column(Float, nullable=False, default=0.0)
    limit_available = Column(Float, nullable=False, default=0.0)
    limit_utilized = Column(Float, nullable=False, default=0.0)
    credit_score = Column(Integer, nullable=True)
    score_factors = Column(JSON, nullable=True)
    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    assigned_at = Column(DateTime(timezone=True), server_default=func.now())
    last_updated = Column(DateTime(timezone=True), onupdate=func.now())
    status = Column(String(20), default="active")
    is_blocked = Column(Boolean, default=False)
    block_reason = Column(String(255), nullable=True)
    delinquency_score = Column(Integer, default=0)
    last_delinquency_check = Column(DateTime(timezone=True), nullable=True)
    
    def __repr__(self):
        return f"<CreditLimit(retailer_id={self.retailer_id}, total={self.limit_total}, available={self.limit_available})>"


class CreditLimitHistory(Base):
    """Tracks all credit limit changes for audit and analysis."""
    __tablename__ = "credit_limit_history"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    retailer_id = Column(Integer, ForeignKey("retailers.id"), nullable=False, index=True)
    credit_limit_id = Column(Integer, ForeignKey("credit_limits.id"), nullable=False, index=True)
    old_limit_total = Column(Float, nullable=True)
    new_limit_total = Column(Float, nullable=False)
    old_limit_available = Column(Float, nullable=True)
    new_limit_available = Column(Float, nullable=False)
    change_reason = Column(String(100), nullable=False)
    change_details = Column(JSON, nullable=True)
    changed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    changed_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<CreditLimitHistory(retailer_id={self.retailer_id}, old={self.old_limit_total}, new={self.new_limit_total})>"


class DelinquencyRecord(Base):
    """Tracks retailer delinquency events for credit decisions."""
    __tablename__ = "delinquency_records"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    retailer_id = Column(Integer, ForeignKey("retailers.id"), nullable=False, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True, index=True)
    delinquency_type = Column(String(50), nullable=False)
    days_overdue = Column(Integer, default=0)
    amount_overdue = Column(Float, default=0.0)
    severity = Column(String(20), default="low")
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    notes = Column(String(500), nullable=True)
    
    def __repr__(self):
        return f"<DelinquencyRecord(retailer_id={self.retailer_id}, type={self.delinquency_type}, severity={self.severity})>"


class CreditScoreHistory(Base):
    __tablename__ = "credit_score_history"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    retailer_id = Column(Integer, ForeignKey("retailers.id"), nullable=False, index=True)
    score = Column(Integer, nullable=False)
    factors = Column(JSON, nullable=True)
    data_sources = Column(JSON, nullable=True)
    calculated_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<CreditScoreHistory(retailer_id={self.retailer_id}, score={self.score})>"


class BlockRule(Base):
    """Configurable rules for applying soft/hard blocks on entities."""
    __tablename__ = "block_rules"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    entity_type = Column(String(20), nullable=False)
    block_type = Column(String(10), nullable=False)
    condition_type = Column(String(50), nullable=False)
    operator = Column(String(10), nullable=False)
    threshold_value = Column(String(100), nullable=False)
    priority = Column(Integer, default=100)
    is_active = Column(Boolean, default=True)
    auto_remove_on_resolution = Column(Boolean, default=True)
    notification_message = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<BlockRule(id={self.id}, name={self.name}, type={self.block_type})>"


class BlockRecord(Base):
    """Records of blocks applied to entities."""
    __tablename__ = "block_records"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    entity_type = Column(String(20), nullable=False)
    entity_id = Column(Integer, nullable=False, index=True)
    block_type = Column(String(10), nullable=False)
    block_rule_id = Column(Integer, ForeignKey("block_rules.id"), nullable=True)
    reason = Column(Text, nullable=False)
    status = Column(String(20), default="active")
    triggered_value = Column(String(100), nullable=True)
    blocked_at = Column(DateTime(timezone=True), server_default=func.now())
    blocked_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    removed_at = Column(DateTime(timezone=True), nullable=True)
    removed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    removal_reason = Column(Text, nullable=True)
    
    def __repr__(self):
        return f"<BlockRecord(id={self.id}, entity_type={self.entity_type}, entity_id={self.entity_id}, type={self.block_type})>"


class BlockOverride(Base):
    """Admin overrides for soft blocks."""
    __tablename__ = "block_overrides"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    block_record_id = Column(Integer, ForeignKey("block_records.id"), nullable=False, index=True)
    override_reason = Column(Text, nullable=False)
    override_type = Column(String(20), default="temporary")
    transaction_limit = Column(Float, nullable=True)
    valid_from = Column(DateTime(timezone=True), server_default=func.now())
    valid_until = Column(DateTime(timezone=True), nullable=True)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    approved_at = Column(DateTime(timezone=True), server_default=func.now())
    is_active = Column(Boolean, default=True)
    usage_count = Column(Integer, default=0)
    max_usage_count = Column(Integer, nullable=True)
    
    def __repr__(self):
        return f"<BlockOverride(id={self.id}, block_record_id={self.block_record_id}, active={self.is_active})>"


class BlockCheckLog(Base):
    """Audit log for block rule evaluations."""
    __tablename__ = "block_check_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    entity_type = Column(String(20), nullable=False)
    entity_id = Column(Integer, nullable=False, index=True)
    check_context = Column(String(50), nullable=True)
    rules_evaluated = Column(Integer, default=0)
    rules_triggered = Column(JSON, nullable=True)
    block_applied = Column(Boolean, default=False)
    block_type_applied = Column(String(10), nullable=True)
    override_used = Column(Boolean, default=False)
    override_id = Column(Integer, ForeignKey("block_overrides.id"), nullable=True)
    final_decision = Column(String(20), nullable=False)
    checked_at = Column(DateTime(timezone=True), server_default=func.now())
    checked_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    evaluation_data = Column(JSON, nullable=True)
    
    def __repr__(self):
        return f"<BlockCheckLog(id={self.id}, entity={self.entity_type}:{self.entity_id}, decision={self.final_decision})>"
