from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey, Text, Enum, JSON
from sqlalchemy.sql import func
from core.database import Base
import enum


class ExposureStatus(str, enum.Enum):
    PENDING = "pending"
    RESERVED = "reserved"
    ACTIVE = "active"
    RELEASED = "released"
    ACTIVATED = "activated"
    BLOCKED = "blocked"


class GuaranteeStatus(str, enum.Enum):
    PENDING = "pending"
    ACTIVATED = "activated"
    PAYOUT_INITIATED = "payout_initiated"
    PAYOUT_COMPLETED = "payout_completed"
    PAYOUT_FAILED = "payout_failed"
    RECOVERED = "recovered"
    PARTIALLY_RECOVERED = "partially_recovered"
    REVERSED = "reversed"


class SettlementStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REVERSED = "reversed"


class FeeType(str, enum.Enum):
    PLATFORM_FEE = "platform_fee"
    PROCESSING_FEE = "processing_fee"
    GST = "gst"
    LATE_FEE = "late_fee"
    PENALTY = "penalty"


class RecoveryType(str, enum.Enum):
    RETAILER_PAYMENT = "retailer_payment"
    LOAN_REPAYMENT = "loan_repayment"
    COLLATERAL = "collateral"
    WRITE_OFF = "write_off"


class Exposure(Base):
    __tablename__ = "exposures"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), unique=True, nullable=False, index=True)
    retailer_id = Column(Integer, ForeignKey("retailers.id"), nullable=False, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False, index=True)
    amount_reserved = Column(Float, nullable=False)
    amount_utilized = Column(Float, default=0.0)
    status = Column(String(20), default=ExposureStatus.RESERVED.value)
    lock_version = Column(Integer, default=0)
    reserved_at = Column(DateTime(timezone=True), server_default=func.now())
    released_at = Column(DateTime(timezone=True), nullable=True)
    activated_at = Column(DateTime(timezone=True), nullable=True)
    blocked_at = Column(DateTime(timezone=True), nullable=True)
    block_reason = Column(Text, nullable=True)
    
    def __repr__(self):
        return f"<Exposure(id={self.id}, invoice_id={self.invoice_id}, status={self.status})>"


class GuaranteeEvent(Base):
    __tablename__ = "guarantee_events"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    exposure_id = Column(Integer, ForeignKey("exposures.id"), nullable=False, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False, index=True)
    retailer_id = Column(Integer, ForeignKey("retailers.id"), nullable=False, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False, index=True)
    payout_amount = Column(Float, nullable=False)
    fee_amount = Column(Float, default=0.0)
    net_payout = Column(Float, nullable=True)
    status = Column(String(30), default=GuaranteeStatus.PENDING.value)
    payout_reference = Column(String(100), nullable=True)
    payout_initiated_at = Column(DateTime(timezone=True), nullable=True)
    payout_completed_at = Column(DateTime(timezone=True), nullable=True)
    payout_failed_at = Column(DateTime(timezone=True), nullable=True)
    failure_reason = Column(Text, nullable=True)
    recovery_amount = Column(Float, default=0.0)
    reversed_at = Column(DateTime(timezone=True), nullable=True)
    reversal_reason = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<GuaranteeEvent(id={self.id}, invoice_id={self.invoice_id}, status={self.status})>"


class RetailerBlock(Base):
    """Tracks soft/hard blocks on retailers."""
    __tablename__ = "retailer_blocks"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    retailer_id = Column(Integer, ForeignKey("retailers.id"), nullable=False, index=True)
    block_type = Column(String(10), nullable=False)
    reason = Column(Text, nullable=False)
    blocked_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    blocked_at = Column(DateTime(timezone=True), server_default=func.now())
    unblocked_at = Column(DateTime(timezone=True), nullable=True)
    unblocked_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    is_active = Column(Integer, default=1)
    
    def __repr__(self):
        return f"<RetailerBlock(retailer_id={self.retailer_id}, type={self.block_type})>"


class SupplierBlock(Base):
    """Tracks soft/hard blocks on suppliers."""
    __tablename__ = "supplier_blocks"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False, index=True)
    block_type = Column(String(10), nullable=False)
    reason = Column(Text, nullable=False)
    blocked_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    blocked_at = Column(DateTime(timezone=True), server_default=func.now())
    unblocked_at = Column(DateTime(timezone=True), nullable=True)
    unblocked_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    is_active = Column(Integer, default=1)
    
    def __repr__(self):
        return f"<SupplierBlock(supplier_id={self.supplier_id}, type={self.block_type})>"


class PayoutSettlement(Base):
    """Tracks payout settlement details with fee breakdown."""
    __tablename__ = "payout_settlements"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    guarantee_event_id = Column(Integer, ForeignKey("guarantee_events.id"), nullable=False, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False, index=True)
    
    gross_amount = Column(Float, nullable=False)
    platform_fee = Column(Float, default=0.0)
    processing_fee = Column(Float, default=0.0)
    gst_amount = Column(Float, default=0.0)
    other_fees = Column(Float, default=0.0)
    total_fees = Column(Float, default=0.0)
    net_payout = Column(Float, nullable=False)
    
    fee_breakdown = Column(JSON, nullable=True)
    
    payment_method = Column(String(50), nullable=True)
    bank_reference = Column(String(100), nullable=True)
    utr_number = Column(String(50), nullable=True)
    
    status = Column(String(30), default=SettlementStatus.PENDING.value)
    
    initiated_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    failed_at = Column(DateTime(timezone=True), nullable=True)
    failure_reason = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    
    reversed_at = Column(DateTime(timezone=True), nullable=True)
    reversal_reason = Column(Text, nullable=True)
    reversal_reference = Column(String(100), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    def __repr__(self):
        return f"<PayoutSettlement(id={self.id}, guarantee_event={self.guarantee_event_id}, status={self.status})>"


class SettlementFeeConfig(Base):
    """Configurable fee rates per tenant/supplier."""
    __tablename__ = "settlement_fee_configs"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True, index=True)
    
    platform_fee_pct = Column(Float, default=2.0)
    processing_fee_pct = Column(Float, default=0.5)
    gst_pct = Column(Float, default=18.0)
    min_platform_fee = Column(Float, default=0.0)
    max_platform_fee = Column(Float, nullable=True)
    
    is_active = Column(Integer, default=1)
    valid_from = Column(DateTime(timezone=True), server_default=func.now())
    valid_until = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<SettlementFeeConfig(id={self.id}, tenant={self.tenant_id}, supplier={self.supplier_id})>"


class RecoveryRecord(Base):
    """Tracks recovery of defaulted amounts from retailers."""
    __tablename__ = "recovery_records"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    guarantee_event_id = Column(Integer, ForeignKey("guarantee_events.id"), nullable=False, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False, index=True)
    retailer_id = Column(Integer, ForeignKey("retailers.id"), nullable=False, index=True)
    
    recovery_type = Column(String(30), default=RecoveryType.RETAILER_PAYMENT.value)
    amount = Column(Float, nullable=False)
    payment_reference = Column(String(100), nullable=True)
    
    notes = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    def __repr__(self):
        return f"<RecoveryRecord(id={self.id}, guarantee_event={self.guarantee_event_id}, amount={self.amount})>"


class PayoutReversal(Base):
    """Tracks payout reversals with detailed audit."""
    __tablename__ = "payout_reversals"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    settlement_id = Column(Integer, ForeignKey("payout_settlements.id"), nullable=False, index=True)
    guarantee_event_id = Column(Integer, ForeignKey("guarantee_events.id"), nullable=False, index=True)
    
    original_amount = Column(Float, nullable=False)
    reversal_amount = Column(Float, nullable=False)
    
    reason = Column(Text, nullable=False)
    reversal_type = Column(String(30), nullable=False)
    
    bank_reference = Column(String(100), nullable=True)
    status = Column(String(30), default="pending")
    
    initiated_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    initiated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    def __repr__(self):
        return f"<PayoutReversal(id={self.id}, settlement={self.settlement_id}, amount={self.reversal_amount})>"
