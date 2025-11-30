from sqlalchemy.orm import Session
from sqlalchemy import func as sql_func
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from decimal import Decimal
import json
import csv
import io
from core.event_bus import event_bus, EventPayload, EventTopics
from core.logging_config import get_logger
from .models import (
    LedgerEntry, Account, Journal, JournalEntry, PartyBalance,
    TaxComponent, InvoiceNumberSequence, SyncQueue,
    AccountType, EntryType, JournalStatus
)
from .schemas import (
    LedgerEntryCreate, AccountCreate, JournalCreate,
    TaxComponentCreate, InvoiceSequenceCreate, SyncQueueCreate
)

logger = get_logger(__name__)


class AccountService:
    """Double-entry accounting - chart of accounts management."""
    
    @staticmethod
    def create_account(db: Session, data: AccountCreate, tenant_id: int = None) -> Account:
        """Create a new account in the chart of accounts."""
        existing = db.query(Account).filter(
            Account.tenant_id == tenant_id,
            Account.code == data.code
        ).first()
        if existing:
            raise ValueError(f"Account with code '{data.code}' already exists")
        
        account = Account(
            tenant_id=tenant_id,
            code=data.code,
            name=data.name,
            account_type=data.account_type,
            parent_id=data.parent_id,
            description=data.description,
            opening_balance=data.opening_balance,
            current_balance=data.opening_balance
        )
        db.add(account)
        db.commit()
        db.refresh(account)
        
        logger.info(f"Account created: {account.code} - {account.name}")
        return account
    
    @staticmethod
    def get_accounts(
        db: Session,
        tenant_id: int = None,
        account_type: str = None,
        active_only: bool = True
    ) -> List[Account]:
        """Get chart of accounts."""
        query = db.query(Account)
        if tenant_id:
            query = query.filter(Account.tenant_id == tenant_id)
        if account_type:
            query = query.filter(Account.account_type == account_type)
        if active_only:
            query = query.filter(Account.is_active == True)
        return query.order_by(Account.code).all()
    
    @staticmethod
    def get_account(db: Session, account_id: int, tenant_id: int = None) -> Optional[Account]:
        """Get account by ID with tenant isolation."""
        query = db.query(Account).filter(Account.id == account_id)
        if tenant_id:
            query = query.filter(Account.tenant_id == tenant_id)
        return query.first()
    
    @staticmethod
    def get_account_balance(db: Session, account_id: int, tenant_id: int = None) -> Decimal:
        """Get current balance for an account with tenant isolation."""
        account = AccountService.get_account(db, account_id, tenant_id)
        return account.current_balance if account else Decimal("0.00")
    
    @staticmethod
    def update_account_balance(db: Session, account_id: int, amount: Decimal, entry_type: str, tenant_id: int = None):
        """Update account balance based on entry type with tenant isolation."""
        account = AccountService.get_account(db, account_id, tenant_id)
        if not account:
            raise ValueError(f"Account {account_id} not found or access denied")
        
        if account.account_type in [AccountType.ASSET.value, AccountType.EXPENSE.value]:
            if entry_type == EntryType.DEBIT.value:
                account.current_balance += amount
            else:
                account.current_balance -= amount
        else:
            if entry_type == EntryType.CREDIT.value:
                account.current_balance += amount
            else:
                account.current_balance -= amount
        
        db.commit()
    
    @staticmethod
    def validate_accounts_tenant(db: Session, account_ids: List[int], tenant_id: int) -> bool:
        """Validate that all accounts belong to the same tenant."""
        if not tenant_id:
            return True
        for account_id in account_ids:
            account = db.query(Account).filter(
                Account.id == account_id,
                Account.tenant_id == tenant_id
            ).first()
            if not account:
                return False
        return True


class JournalService:
    """Double-entry journal management."""
    
    @staticmethod
    def generate_journal_number(db: Session, tenant_id: int = None) -> str:
        """Generate unique journal number."""
        today = datetime.utcnow()
        prefix = f"JV{today.strftime('%Y%m')}"
        
        last_journal = db.query(Journal).filter(
            Journal.tenant_id == tenant_id,
            Journal.journal_number.like(f"{prefix}%")
        ).order_by(Journal.id.desc()).first()
        
        if last_journal:
            last_num = int(last_journal.journal_number[-5:])
            new_num = last_num + 1
        else:
            new_num = 1
        
        return f"{prefix}{new_num:05d}"
    
    @staticmethod
    def create_journal(
        db: Session,
        data: JournalCreate,
        tenant_id: int = None,
        created_by: int = None
    ) -> Journal:
        """Create a journal entry with debit/credit entries with tenant isolation."""
        account_ids = [e.account_id for e in data.entries]
        if tenant_id and not AccountService.validate_accounts_tenant(db, account_ids, tenant_id):
            raise ValueError("One or more accounts do not belong to this tenant")
        
        total_debit = sum(e.amount for e in data.entries if e.entry_type == EntryType.DEBIT.value)
        total_credit = sum(e.amount for e in data.entries if e.entry_type == EntryType.CREDIT.value)
        
        if total_debit != total_credit:
            raise ValueError(f"Journal not balanced: Debit={total_debit}, Credit={total_credit}")
        
        journal = Journal(
            tenant_id=tenant_id,
            journal_number=JournalService.generate_journal_number(db, tenant_id),
            journal_date=data.journal_date,
            description=data.description,
            reference_type=data.reference_type,
            reference_id=data.reference_id,
            total_debit=total_debit,
            total_credit=total_credit,
            created_by=created_by,
            status=JournalStatus.DRAFT.value
        )
        db.add(journal)
        db.flush()
        
        for entry_data in data.entries:
            entry = JournalEntry(
                journal_id=journal.id,
                account_id=entry_data.account_id,
                entry_type=entry_data.entry_type,
                amount=entry_data.amount,
                description=entry_data.description
            )
            db.add(entry)
        
        db.commit()
        db.refresh(journal)
        
        logger.info(f"Journal created: {journal.journal_number}")
        return journal
    
    @staticmethod
    def get_journal(db: Session, journal_id: int, tenant_id: int = None) -> Optional[Journal]:
        """Get a journal entry by ID with tenant isolation."""
        query = db.query(Journal).filter(Journal.id == journal_id)
        if tenant_id:
            query = query.filter(Journal.tenant_id == tenant_id)
        return query.first()
    
    @staticmethod
    def post_journal(db: Session, journal_id: int, posted_by: int, tenant_id: int = None) -> Journal:
        """Post a journal entry and update account balances with tenant isolation."""
        journal = JournalService.get_journal(db, journal_id, tenant_id)
        if not journal:
            raise ValueError("Journal not found")
        
        if journal.status != JournalStatus.DRAFT.value:
            raise ValueError(f"Cannot post journal with status '{journal.status}'")
        
        for entry in journal.entries:
            AccountService.update_account_balance(
                db, entry.account_id, entry.amount, entry.entry_type, tenant_id=tenant_id
            )
        
        journal.status = JournalStatus.POSTED.value
        journal.posted_by = posted_by
        journal.posted_at = datetime.utcnow()
        db.commit()
        db.refresh(journal)
        
        logger.info(f"Journal posted: {journal.journal_number}")
        return journal
    
    @staticmethod
    def void_journal(db: Session, journal_id: int, voided_by: int, reason: str, tenant_id: int = None) -> Journal:
        """Void a journal entry and reverse account balances with tenant isolation."""
        journal = JournalService.get_journal(db, journal_id, tenant_id)
        if not journal:
            raise ValueError("Journal not found")
        
        if journal.status == JournalStatus.VOIDED.value:
            raise ValueError("Journal is already voided")
        
        if journal.status == JournalStatus.POSTED.value:
            for entry in journal.entries:
                reverse_type = EntryType.CREDIT.value if entry.entry_type == EntryType.DEBIT.value else EntryType.DEBIT.value
                AccountService.update_account_balance(
                    db, entry.account_id, entry.amount, reverse_type, tenant_id=tenant_id
                )
        
        journal.status = JournalStatus.VOIDED.value
        journal.voided_by = voided_by
        journal.voided_at = datetime.utcnow()
        journal.void_reason = reason
        db.commit()
        db.refresh(journal)
        
        logger.info(f"Journal voided: {journal.journal_number}")
        return journal
    
    @staticmethod
    def get_journals(
        db: Session,
        tenant_id: int = None,
        status: str = None,
        from_date: datetime = None,
        to_date: datetime = None,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[Journal], int]:
        """Get journals with filtering."""
        query = db.query(Journal)
        if tenant_id:
            query = query.filter(Journal.tenant_id == tenant_id)
        if status:
            query = query.filter(Journal.status == status)
        if from_date:
            query = query.filter(Journal.journal_date >= from_date)
        if to_date:
            query = query.filter(Journal.journal_date <= to_date)
        
        total = query.count()
        journals = query.order_by(Journal.journal_date.desc()).offset(skip).limit(limit).all()
        return journals, total


class AgingService:
    """Aging buckets and balance tracking."""
    
    @staticmethod
    def get_or_create_party_balance(
        db: Session,
        party_type: str,
        party_id: int,
        tenant_id: int = None
    ) -> PartyBalance:
        """Get or create party balance record."""
        balance = db.query(PartyBalance).filter(
            PartyBalance.tenant_id == tenant_id,
            PartyBalance.party_type == party_type,
            PartyBalance.party_id == party_id
        ).first()
        
        if not balance:
            balance = PartyBalance(
                tenant_id=tenant_id,
                party_type=party_type,
                party_id=party_id
            )
            db.add(balance)
            db.commit()
            db.refresh(balance)
        
        return balance
    
    @staticmethod
    def update_party_balance(
        db: Session,
        party_type: str,
        party_id: int,
        amount: Decimal,
        is_credit: bool = True,
        tenant_id: int = None
    ) -> PartyBalance:
        """Update party balance when invoice created or payment received."""
        balance = AgingService.get_or_create_party_balance(db, party_type, party_id, tenant_id)
        
        if is_credit:
            balance.current_balance += amount
            balance.credit_utilized += amount
            balance.last_invoice_date = datetime.utcnow()
        else:
            balance.current_balance -= amount
            balance.credit_utilized = max(Decimal("0.00"), balance.credit_utilized - amount)
            balance.last_payment_date = datetime.utcnow()
        
        db.commit()
        db.refresh(balance)
        return balance
    
    @staticmethod
    def calculate_aging_buckets(db: Session, tenant_id: int = None) -> Dict[str, Any]:
        """Calculate aging buckets for all parties."""
        from services.invoice_service.models import Invoice, InvoiceStatus
        
        today = datetime.utcnow()
        
        balances = db.query(PartyBalance).filter(
            PartyBalance.tenant_id == tenant_id
        ).all()
        
        for balance in balances:
            outstanding = db.query(Invoice).filter(
                Invoice.retailer_id == balance.party_id if balance.party_type == "retailer" else Invoice.supplier_id == balance.party_id,
                Invoice.status.in_([InvoiceStatus.PENDING.value, InvoiceStatus.ACTIVE.value, InvoiceStatus.OVERDUE.value])
            ).all()
            
            balance.bucket_0_30 = Decimal("0.00")
            balance.bucket_31_60 = Decimal("0.00")
            balance.bucket_61_90 = Decimal("0.00")
            balance.bucket_90_plus = Decimal("0.00")
            
            for invoice in outstanding:
                days_old = (today - invoice.due_date).days if invoice.due_date else 0
                amount = Decimal(str(invoice.total_amount))
                
                if days_old <= 30:
                    balance.bucket_0_30 += amount
                elif days_old <= 60:
                    balance.bucket_31_60 += amount
                elif days_old <= 90:
                    balance.bucket_61_90 += amount
                else:
                    balance.bucket_90_plus += amount
            
            balance.current_balance = (
                balance.bucket_0_30 + balance.bucket_31_60 +
                balance.bucket_61_90 + balance.bucket_90_plus
            )
        
        db.commit()
        
        return {
            "total_parties": len(balances),
            "total_outstanding": sum(b.current_balance for b in balances),
            "bucket_0_30": sum(b.bucket_0_30 for b in balances),
            "bucket_31_60": sum(b.bucket_31_60 for b in balances),
            "bucket_61_90": sum(b.bucket_61_90 for b in balances),
            "bucket_90_plus": sum(b.bucket_90_plus for b in balances)
        }
    
    @staticmethod
    def get_aging_report(
        db: Session,
        party_type: str,
        tenant_id: int = None
    ) -> Dict[str, Any]:
        """Get aging report for a party type."""
        balances = db.query(PartyBalance).filter(
            PartyBalance.tenant_id == tenant_id,
            PartyBalance.party_type == party_type,
            PartyBalance.current_balance > 0
        ).order_by(PartyBalance.current_balance.desc()).all()
        
        return {
            "party_type": party_type,
            "total_outstanding": sum(b.current_balance for b in balances),
            "bucket_0_30": sum(b.bucket_0_30 for b in balances),
            "bucket_31_60": sum(b.bucket_31_60 for b in balances),
            "bucket_61_90": sum(b.bucket_61_90 for b in balances),
            "bucket_90_plus": sum(b.bucket_90_plus for b in balances),
            "parties": [
                {
                    "party_id": b.party_id,
                    "current_balance": float(b.current_balance),
                    "bucket_0_30": float(b.bucket_0_30),
                    "bucket_31_60": float(b.bucket_31_60),
                    "bucket_61_90": float(b.bucket_61_90),
                    "bucket_90_plus": float(b.bucket_90_plus),
                    "credit_limit": float(b.credit_limit),
                    "credit_utilized": float(b.credit_utilized)
                }
                for b in balances
            ]
        }


class TaxService:
    """Tax component management for GST-ready invoicing."""
    
    @staticmethod
    def create_tax_component(db: Session, data: TaxComponentCreate, tenant_id: int = None) -> TaxComponent:
        """Create a tax component."""
        existing = db.query(TaxComponent).filter(
            TaxComponent.tenant_id == tenant_id,
            TaxComponent.code == data.code
        ).first()
        if existing:
            raise ValueError(f"Tax component with code '{data.code}' already exists")
        
        tax = TaxComponent(
            tenant_id=tenant_id,
            name=data.name,
            code=data.code,
            rate=data.rate,
            description=data.description
        )
        db.add(tax)
        db.commit()
        db.refresh(tax)
        return tax
    
    @staticmethod
    def get_tax_components(db: Session, tenant_id: int = None) -> List[TaxComponent]:
        """Get all active tax components."""
        query = db.query(TaxComponent).filter(TaxComponent.is_active == True)
        if tenant_id:
            query = query.filter(TaxComponent.tenant_id == tenant_id)
        return query.all()
    
    @staticmethod
    def calculate_tax(amount: Decimal, rate: Decimal) -> Decimal:
        """Calculate tax amount."""
        return (amount * rate) / Decimal("100")


class InvoiceSequenceService:
    """Auto-numbering per supplier."""
    
    @staticmethod
    def get_sequence(
        db: Session,
        supplier_id: int,
        tenant_id: int = None
    ) -> Optional[InvoiceNumberSequence]:
        """Get existing invoice number sequence for supplier (does not auto-create)."""
        query = db.query(InvoiceNumberSequence).filter(
            InvoiceNumberSequence.supplier_id == supplier_id
        )
        if tenant_id:
            query = query.filter(InvoiceNumberSequence.tenant_id == tenant_id)
        return query.first()
    
    @staticmethod
    def get_or_create_sequence(
        db: Session,
        supplier_id: int,
        tenant_id: int = None,
        auto_create: bool = True
    ) -> Optional[InvoiceNumberSequence]:
        """Get or optionally create invoice number sequence for supplier."""
        sequence = InvoiceSequenceService.get_sequence(db, supplier_id, tenant_id)
        
        if not sequence and auto_create:
            sequence = InvoiceNumberSequence(
                tenant_id=tenant_id,
                supplier_id=supplier_id
            )
            db.add(sequence)
            db.commit()
            db.refresh(sequence)
        
        return sequence
    
    @staticmethod
    def create_sequence(
        db: Session,
        supplier_id: int,
        tenant_id: int = None,
        prefix: str = None,
        suffix: str = None,
        padding_length: int = 5,
        fiscal_year: str = None,
        reset_on_fiscal_year: bool = True
    ) -> InvoiceNumberSequence:
        """Explicitly create or update a sequence configuration for supplier."""
        sequence = InvoiceSequenceService.get_sequence(db, supplier_id, tenant_id)
        
        if sequence:
            if prefix is not None:
                sequence.prefix = prefix
            if suffix is not None:
                sequence.suffix = suffix
            if padding_length:
                sequence.padding_length = padding_length
            if fiscal_year is not None:
                sequence.fiscal_year = fiscal_year
            sequence.reset_on_fiscal_year = reset_on_fiscal_year
        else:
            sequence = InvoiceNumberSequence(
                tenant_id=tenant_id,
                supplier_id=supplier_id,
                prefix=prefix,
                suffix=suffix,
                padding_length=padding_length,
                fiscal_year=fiscal_year,
                reset_on_fiscal_year=reset_on_fiscal_year
            )
            db.add(sequence)
        
        db.commit()
        db.refresh(sequence)
        return sequence
    
    @staticmethod
    def get_next_invoice_number(
        db: Session,
        supplier_id: int,
        tenant_id: int = None
    ) -> Optional[str]:
        """Get next invoice number for supplier. Returns None if no sequence configured."""
        sequence = InvoiceSequenceService.get_sequence(db, supplier_id, tenant_id)
        
        if not sequence:
            return None
        
        sequence.current_number += 1
        db.commit()
        
        number_str = str(sequence.current_number).zfill(sequence.padding_length)
        
        parts = []
        if sequence.prefix:
            parts.append(sequence.prefix)
        parts.append(number_str)
        if sequence.suffix:
            parts.append(sequence.suffix)
        
        return "-".join(parts) if len(parts) > 1 else number_str
    
    @staticmethod
    def has_sequence(db: Session, supplier_id: int, tenant_id: int = None) -> bool:
        """Check if supplier has a configured sequence."""
        return InvoiceSequenceService.get_sequence(db, supplier_id, tenant_id) is not None


class ExportService:
    """Export capabilities for CSV, Excel, JSON, GSTR-1."""
    
    @staticmethod
    def export_ledger_csv(entries: List[LedgerEntry]) -> str:
        """Export ledger entries to CSV."""
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "ID", "Event Type", "Entity Type", "Entity ID", "Action",
            "Amount", "Currency", "Actor ID", "Created At"
        ])
        
        for entry in entries:
            writer.writerow([
                entry.id, entry.event_type, entry.entity_type, entry.entity_id,
                entry.action, entry.amount, entry.currency, entry.actor_id,
                entry.created_at.isoformat() if entry.created_at else ""
            ])
        
        return output.getvalue()
    
    @staticmethod
    def export_ledger_json(entries: List[LedgerEntry]) -> str:
        """Export ledger entries to JSON."""
        data = [
            {
                "id": entry.id,
                "event_type": entry.event_type,
                "entity_type": entry.entity_type,
                "entity_id": entry.entity_id,
                "action": entry.action,
                "amount": entry.amount,
                "currency": entry.currency,
                "payload": entry.payload,
                "actor_id": entry.actor_id,
                "created_at": entry.created_at.isoformat() if entry.created_at else None
            }
            for entry in entries
        ]
        return json.dumps(data, indent=2)
    
    @staticmethod
    def export_gstr1(
        db: Session,
        gstin: str,
        from_date: datetime,
        to_date: datetime,
        tenant_id: int = None
    ) -> Dict[str, Any]:
        """Export GSTR-1 format data."""
        from services.invoice_service.models import Invoice
        
        invoices = db.query(Invoice).filter(
            Invoice.created_at >= from_date,
            Invoice.created_at <= to_date
        ).all()
        
        b2b = []
        b2cs = []
        hsn_summary = {}
        
        for invoice in invoices:
            invoice_data = {
                "inum": invoice.invoice_number,
                "idt": invoice.created_at.strftime("%d-%m-%Y") if invoice.created_at else "",
                "val": float(invoice.total_amount),
                "pos": "27",
                "rchrg": "N",
                "inv_typ": "R",
                "itms": [{
                    "num": 1,
                    "itm_det": {
                        "txval": float(invoice.amount),
                        "rt": 18.0,
                        "camt": float(invoice.tax_amount / 2) if invoice.tax_amount else 0,
                        "samt": float(invoice.tax_amount / 2) if invoice.tax_amount else 0
                    }
                }]
            }
            b2b.append(invoice_data)
        
        fp = from_date.strftime("%m%Y")
        
        return {
            "gstin": gstin,
            "fp": fp,
            "b2b": b2b,
            "b2cs": b2cs,
            "hsn": {"data": list(hsn_summary.values())}
        }


class LedgerService:
    """Main ledger service - append-only immutable ledger."""
    
    @staticmethod
    def create_entry(db: Session, data: LedgerEntryCreate, tenant_id: int = None) -> LedgerEntry:
        """Create a new ledger entry (append-only)."""
        entry = LedgerEntry(
            tenant_id=tenant_id,
            event_type=data.event_type,
            entity_type=data.entity_type,
            entity_id=data.entity_id,
            action=data.action,
            amount=data.amount,
            currency=data.currency,
            payload=data.payload,
            actor_id=data.actor_id,
            actor_type=data.actor_type
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        
        logger.info(f"Ledger entry created: {entry.id}, type: {entry.event_type}")
        return entry
    
    @staticmethod
    def record_event(
        db: Session,
        event_type: str,
        entity_type: str,
        entity_id: int,
        action: str,
        amount: float = None,
        payload: Dict[str, Any] = None,
        actor_id: int = None,
        actor_type: str = None,
        tenant_id: int = None
    ) -> LedgerEntry:
        """Convenience method to record an event."""
        data = LedgerEntryCreate(
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            amount=str(amount) if amount else None,
            payload=payload,
            actor_id=actor_id,
            actor_type=actor_type
        )
        return LedgerService.create_entry(db, data, tenant_id)
    
    @staticmethod
    def get_entries(
        db: Session,
        tenant_id: int = None,
        event_type: str = None,
        entity_type: str = None,
        entity_id: int = None,
        from_date: datetime = None,
        to_date: datetime = None,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[LedgerEntry], int]:
        """Query ledger entries with filters."""
        query = db.query(LedgerEntry)
        
        if tenant_id:
            query = query.filter(LedgerEntry.tenant_id == tenant_id)
        if event_type:
            query = query.filter(LedgerEntry.event_type == event_type)
        if entity_type:
            query = query.filter(LedgerEntry.entity_type == entity_type)
        if entity_id:
            query = query.filter(LedgerEntry.entity_id == entity_id)
        if from_date:
            query = query.filter(LedgerEntry.created_at >= from_date)
        if to_date:
            query = query.filter(LedgerEntry.created_at <= to_date)
        
        total = query.count()
        entries = query.order_by(LedgerEntry.created_at.desc()).offset(skip).limit(limit).all()
        return entries, total
    
    @staticmethod
    def get_entry(db: Session, entry_id: int, tenant_id: int = None) -> Optional[LedgerEntry]:
        """Get a specific ledger entry with tenant isolation."""
        query = db.query(LedgerEntry).filter(LedgerEntry.id == entry_id)
        if tenant_id:
            query = query.filter(LedgerEntry.tenant_id == tenant_id)
        return query.first()
    
    @staticmethod
    def get_entity_history(
        db: Session, 
        entity_type: str, 
        entity_id: int,
        tenant_id: int = None
    ) -> List[LedgerEntry]:
        """Get complete history for an entity with tenant isolation."""
        query = db.query(LedgerEntry).filter(
            LedgerEntry.entity_type == entity_type,
            LedgerEntry.entity_id == entity_id
        )
        if tenant_id:
            query = query.filter(LedgerEntry.tenant_id == tenant_id)
        return query.order_by(LedgerEntry.created_at.asc()).all()
    
    @staticmethod
    def get_summary(db: Session, tenant_id: int = None) -> dict:
        """Get ledger summary."""
        query = db.query(LedgerEntry)
        if tenant_id:
            query = query.filter(LedgerEntry.tenant_id == tenant_id)
        
        entries = query.all()
        
        by_type = {}
        by_entity = {}
        
        for entry in entries:
            by_type[entry.event_type] = by_type.get(entry.event_type, 0) + 1
            by_entity[entry.entity_type] = by_entity.get(entry.entity_type, 0) + 1
        
        return {
            "total_entries": len(entries),
            "entries_by_type": by_type,
            "entries_by_entity": by_entity
        }


class SyncService:
    """Offline sync support with conflict resolution."""
    
    @staticmethod
    def queue_sync(
        db: Session,
        data: SyncQueueCreate,
        user_id: int = None,
        tenant_id: int = None
    ) -> SyncQueue:
        """Queue an offline operation for sync."""
        sync_item = SyncQueue(
            tenant_id=tenant_id,
            user_id=user_id,
            device_id=data.device_id,
            entity_type=data.entity_type,
            operation=data.operation,
            payload=data.payload,
            client_timestamp=data.client_timestamp
        )
        db.add(sync_item)
        db.commit()
        db.refresh(sync_item)
        return sync_item
    
    @staticmethod
    def process_sync_queue(db: Session, tenant_id: int = None) -> Dict[str, int]:
        """Process pending sync items."""
        pending = db.query(SyncQueue).filter(
            SyncQueue.tenant_id == tenant_id,
            SyncQueue.status == "pending"
        ).order_by(SyncQueue.client_timestamp.asc()).all()
        
        processed = 0
        failed = 0
        conflicts = 0
        
        for item in pending:
            try:
                item.status = "processed"
                item.processed_at = datetime.utcnow()
                processed += 1
            except Exception as e:
                item.status = "failed"
                item.error_message = str(e)
                failed += 1
        
        db.commit()
        
        return {
            "processed": processed,
            "failed": failed,
            "conflicts": conflicts
        }
    
    @staticmethod
    def get_pending_syncs(
        db: Session, 
        user_id: int = None, 
        device_id: str = None,
        tenant_id: int = None
    ) -> List[SyncQueue]:
        """Get pending sync items for a user/device with tenant isolation."""
        query = db.query(SyncQueue).filter(SyncQueue.status == "pending")
        if tenant_id:
            query = query.filter(SyncQueue.tenant_id == tenant_id)
        if user_id:
            query = query.filter(SyncQueue.user_id == user_id)
        if device_id:
            query = query.filter(SyncQueue.device_id == device_id)
        return query.order_by(SyncQueue.client_timestamp.asc()).all()


def setup_ledger_event_handlers(db_session_factory):
    """Set up event handlers to automatically record events in the ledger."""
    from core.database import SessionLocal
    
    def create_ledger_handler(event_type: str, entity_type: str, action: str):
        def handler(event: EventPayload):
            db = SessionLocal()
            try:
                entity_id = (
                    event.data.get("invoice_id") or 
                    event.data.get("retailer_id") or 
                    event.data.get("exposure_id") or 
                    event.data.get("loan_request_id") or 0
                )
                amount = (
                    event.data.get("amount") or 
                    event.data.get("payout_amount") or 
                    event.data.get("loan_amount")
                )
                
                LedgerService.record_event(
                    db,
                    event_type=event_type,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    action=action,
                    amount=amount,
                    payload=event.data
                )
            except Exception as e:
                logger.error(f"Failed to record ledger entry: {e}")
            finally:
                db.close()
        return handler
    
    event_bus.subscribe(EventTopics.EXPOSURE_RESERVED, create_ledger_handler("exposure.reserved", "exposure", "reserve"))
    event_bus.subscribe(EventTopics.EXPOSURE_RELEASED, create_ledger_handler("exposure.released", "exposure", "release"))
    event_bus.subscribe(EventTopics.GUARANTEE_ACTIVATED, create_ledger_handler("guarantee.activated", "guarantee", "activate"))
    event_bus.subscribe(EventTopics.PAYOUT_INITIATED, create_ledger_handler("payout.initiated", "payout", "initiate"))
    event_bus.subscribe(EventTopics.PAYOUT_COMPLETED, create_ledger_handler("payout.completed", "payout", "complete"))
    event_bus.subscribe(EventTopics.LOAN_REQUESTED, create_ledger_handler("loan.requested", "loan", "request"))
    event_bus.subscribe(EventTopics.LOAN_APPROVED, create_ledger_handler("loan.approved", "loan", "approve"))
    event_bus.subscribe(EventTopics.LOAN_DECLINED, create_ledger_handler("loan.declined", "loan", "decline"))
    event_bus.subscribe(EventTopics.PAYMENT_RECEIVED, create_ledger_handler("payment.received", "payment", "receive"))
    
    logger.info("Ledger event handlers registered")
