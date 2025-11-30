from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey, Text, JSON
from sqlalchemy.sql import func
from core.database import Base
import enum


class PaymentType(str, enum.Enum):
    INVOICE_PAYMENT = "invoice_payment"
    SUPPLIER_PAYOUT = "supplier_payout"
    LOAN_REPAYMENT = "loan_repayment"
    REFUND = "refund"


class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"


class Payment(Base):
    __tablename__ = "payments"
    
    id = Column(Integer, primary_key=True, index=True)
    payment_type = Column(String(30), nullable=False)
    reference_id = Column(Integer, nullable=False)
    reference_type = Column(String(30), nullable=False)
    payer_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    payee_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    amount = Column(Float, nullable=False)
    currency = Column(String(3), default="INR")
    status = Column(String(20), default=PaymentStatus.PENDING.value)
    payment_method = Column(String(50), nullable=True)
    external_reference = Column(String(100), nullable=True)
    gateway_response = Column(JSON, nullable=True)
    notes = Column(Text, nullable=True)
    initiated_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    failed_at = Column(DateTime(timezone=True), nullable=True)
    failure_reason = Column(Text, nullable=True)
    
    def __repr__(self):
        return f"<Payment(id={self.id}, type={self.payment_type}, status={self.status})>"
