from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey, Text, Enum, JSON
from sqlalchemy.sql import func
from core.database import Base
import enum


class PaymentMode(str, enum.Enum):
    PLATFORM_CREDIT = "platform_credit"
    CASH = "cash"
    BANK_TRANSFER = "bank_transfer"
    UPI = "upi"
    CHEQUE = "cheque"


class InvoiceStatus(str, enum.Enum):
    DRAFT = "draft"
    ISSUED = "issued"
    DISPATCHED = "dispatched"
    PENDING = "pending"
    ACTIVE = "active"
    DUE = "due"
    OVERDUE = "overdue"
    PAID = "paid"
    PARTIALLY_PAID = "partially_paid"
    DISPUTED = "disputed"
    DEFAULTED = "defaulted"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class Invoice(Base):
    __tablename__ = "invoices"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    invoice_number = Column(String(50), unique=True, index=True, nullable=False)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False, index=True)
    retailer_id = Column(Integer, ForeignKey("retailers.id"), nullable=False, index=True)
    amount = Column(Float, nullable=False)
    tax_amount = Column(Float, default=0.0)
    total_amount = Column(Float, nullable=False)
    amount_paid = Column(Float, default=0.0)
    amount_due = Column(Float, nullable=True)
    payment_mode = Column(String(20), default=PaymentMode.PLATFORM_CREDIT.value)
    status = Column(String(30), default=InvoiceStatus.DRAFT.value)
    previous_status = Column(String(30), nullable=True)
    issue_date = Column(DateTime(timezone=True), nullable=True)
    dispatch_date = Column(DateTime(timezone=True), nullable=True)
    due_date = Column(DateTime(timezone=True), nullable=False)
    paid_date = Column(DateTime(timezone=True), nullable=True)
    closed_date = Column(DateTime(timezone=True), nullable=True)
    pod_url = Column(String(500), nullable=True)
    pod_uploaded_at = Column(DateTime(timezone=True), nullable=True)
    description = Column(Text, nullable=True)
    items = Column(JSON, nullable=True)
    dispute_reason = Column(Text, nullable=True)
    dispute_raised_at = Column(DateTime(timezone=True), nullable=True)
    dispute_resolved_at = Column(DateTime(timezone=True), nullable=True)
    hsn_codes = Column(JSON, nullable=True)
    tax_breakdown = Column(JSON, nullable=True)
    place_of_supply = Column(String(50), nullable=True)
    is_igst = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<Invoice(id={self.id}, number={self.invoice_number}, status={self.status})>"


class InvoicePayment(Base):
    """Tracks partial payments against invoices."""
    __tablename__ = "invoice_payments"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False, index=True)
    payment_id = Column(Integer, ForeignKey("payments.id"), nullable=True, index=True)
    amount = Column(Float, nullable=False)
    payment_date = Column(DateTime(timezone=True), nullable=False)
    payment_mode = Column(String(30), nullable=True)
    payment_reference = Column(String(100), nullable=True)
    receipt_number = Column(String(50), nullable=True)
    notes = Column(Text, nullable=True)
    reconciled = Column(Integer, default=0)
    reconciled_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<InvoicePayment(id={self.id}, invoice_id={self.invoice_id}, amount={self.amount})>"


class InvoiceStatusHistory(Base):
    """Tracks invoice status transitions."""
    __tablename__ = "invoice_status_history"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False, index=True)
    old_status = Column(String(30), nullable=True)
    new_status = Column(String(30), nullable=False)
    changed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<InvoiceStatusHistory(invoice_id={self.invoice_id}, {self.old_status} -> {self.new_status})>"
