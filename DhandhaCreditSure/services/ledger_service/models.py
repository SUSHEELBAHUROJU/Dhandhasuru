from sqlalchemy import Column, Integer, String, DateTime, JSON, Text, Float, ForeignKey, Boolean, Index, Numeric
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from core.database import Base
import enum


class AccountType(str, enum.Enum):
    ASSET = "asset"
    LIABILITY = "liability"
    EQUITY = "equity"
    REVENUE = "revenue"
    EXPENSE = "expense"


class EntryType(str, enum.Enum):
    DEBIT = "debit"
    CREDIT = "credit"


class JournalStatus(str, enum.Enum):
    DRAFT = "draft"
    POSTED = "posted"
    VOIDED = "voided"


class Account(Base):
    """Chart of accounts - double-entry accounting ready."""
    __tablename__ = "accounts"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    code = Column(String(20), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    account_type = Column(String(20), nullable=False)
    parent_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    opening_balance = Column(Numeric(15, 2), default=0.00)
    current_balance = Column(Numeric(15, 2), default=0.00)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    __table_args__ = (
        Index('idx_account_tenant_code', 'tenant_id', 'code', unique=True),
    )
    
    def __repr__(self):
        return f"<Account(code={self.code}, name={self.name}, type={self.account_type})>"


class Journal(Base):
    """Journal entries - grouping of debit/credit entries."""
    __tablename__ = "journals"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    journal_number = Column(String(50), unique=True, index=True, nullable=False)
    journal_date = Column(DateTime(timezone=True), nullable=False)
    description = Column(Text, nullable=True)
    reference_type = Column(String(50), nullable=True)
    reference_id = Column(Integer, nullable=True)
    status = Column(String(20), default=JournalStatus.DRAFT.value)
    total_debit = Column(Numeric(15, 2), default=0.00)
    total_credit = Column(Numeric(15, 2), default=0.00)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    posted_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    posted_at = Column(DateTime(timezone=True), nullable=True)
    voided_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    voided_at = Column(DateTime(timezone=True), nullable=True)
    void_reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    entries = relationship("JournalEntry", back_populates="journal")
    
    __table_args__ = (
        Index('idx_journal_tenant_date', 'tenant_id', 'journal_date'),
        Index('idx_journal_reference', 'reference_type', 'reference_id'),
    )
    
    def __repr__(self):
        return f"<Journal(number={self.journal_number}, status={self.status})>"


class JournalEntry(Base):
    """Individual debit/credit entries within a journal."""
    __tablename__ = "journal_entries"
    
    id = Column(Integer, primary_key=True, index=True)
    journal_id = Column(Integer, ForeignKey("journals.id"), nullable=False, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False, index=True)
    entry_type = Column(String(10), nullable=False)
    amount = Column(Numeric(15, 2), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    journal = relationship("Journal", back_populates="entries")
    
    __table_args__ = (
        Index('idx_journal_entry_account', 'account_id', 'created_at'),
    )
    
    def __repr__(self):
        return f"<JournalEntry(journal={self.journal_id}, type={self.entry_type}, amount={self.amount})>"


class LedgerEntry(Base):
    """Append-only ledger for event tracking - compatible with existing code."""
    __tablename__ = "ledger_entries"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    event_type = Column(String(50), nullable=False, index=True)
    entity_type = Column(String(50), nullable=False, index=True)
    entity_id = Column(Integer, nullable=False, index=True)
    action = Column(String(50), nullable=False)
    amount = Column(String(50), nullable=True)
    currency = Column(String(3), default="INR")
    payload = Column(JSON, nullable=True)
    actor_id = Column(Integer, nullable=True)
    actor_type = Column(String(20), nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(Text, nullable=True)
    journal_id = Column(Integer, ForeignKey("journals.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    
    __table_args__ = (
        Index('idx_ledger_tenant_entity', 'tenant_id', 'entity_type', 'entity_id'),
        Index('idx_ledger_event_time', 'event_type', 'created_at'),
    )
    
    def __repr__(self):
        return f"<LedgerEntry(id={self.id}, type={self.event_type}, entity={self.entity_type}:{self.entity_id})>"


class PartyBalance(Base):
    """Track outstanding balances per retailer/supplier - for aging reports."""
    __tablename__ = "party_balances"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    party_type = Column(String(20), nullable=False)
    party_id = Column(Integer, nullable=False, index=True)
    opening_balance = Column(Numeric(15, 2), default=0.00)
    current_balance = Column(Numeric(15, 2), default=0.00)
    bucket_0_30 = Column(Numeric(15, 2), default=0.00)
    bucket_31_60 = Column(Numeric(15, 2), default=0.00)
    bucket_61_90 = Column(Numeric(15, 2), default=0.00)
    bucket_90_plus = Column(Numeric(15, 2), default=0.00)
    last_payment_date = Column(DateTime(timezone=True), nullable=True)
    last_invoice_date = Column(DateTime(timezone=True), nullable=True)
    credit_limit = Column(Numeric(15, 2), default=0.00)
    credit_utilized = Column(Numeric(15, 2), default=0.00)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    __table_args__ = (
        Index('idx_party_balance_tenant_party', 'tenant_id', 'party_type', 'party_id', unique=True),
    )
    
    def __repr__(self):
        return f"<PartyBalance(party={self.party_type}:{self.party_id}, balance={self.current_balance})>"


class TaxComponent(Base):
    """Tax components for GST-ready invoicing."""
    __tablename__ = "tax_components"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    name = Column(String(50), nullable=False)
    code = Column(String(20), nullable=False)
    rate = Column(Numeric(5, 2), nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    __table_args__ = (
        Index('idx_tax_tenant_code', 'tenant_id', 'code', unique=True),
    )
    
    def __repr__(self):
        return f"<TaxComponent(code={self.code}, rate={self.rate})>"


class InvoiceNumberSequence(Base):
    """Auto-numbering sequence per supplier."""
    __tablename__ = "invoice_number_sequences"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)
    prefix = Column(String(20), nullable=True)
    suffix = Column(String(20), nullable=True)
    current_number = Column(Integer, default=0)
    padding_length = Column(Integer, default=5)
    fiscal_year = Column(String(10), nullable=True)
    reset_on_fiscal_year = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    __table_args__ = (
        Index('idx_sequence_tenant_supplier', 'tenant_id', 'supplier_id', unique=True),
    )
    
    def __repr__(self):
        return f"<InvoiceNumberSequence(supplier={self.supplier_id}, current={self.current_number})>"


class SyncQueue(Base):
    """Offline sync support - queue for batched uploads."""
    __tablename__ = "sync_queue"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    device_id = Column(String(100), nullable=True)
    entity_type = Column(String(50), nullable=False)
    operation = Column(String(20), nullable=False)
    payload = Column(JSON, nullable=False)
    client_timestamp = Column(DateTime(timezone=True), nullable=False)
    server_timestamp = Column(DateTime(timezone=True), server_default=func.now())
    status = Column(String(20), default="pending")
    error_message = Column(Text, nullable=True)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    conflict_resolution = Column(String(20), nullable=True)
    
    __table_args__ = (
        Index('idx_sync_tenant_status', 'tenant_id', 'status'),
        Index('idx_sync_user_device', 'user_id', 'device_id'),
    )
    
    def __repr__(self):
        return f"<SyncQueue(id={self.id}, entity={self.entity_type}, status={self.status})>"
