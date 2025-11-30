from fastapi import APIRouter, Depends, HTTPException, status, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from decimal import Decimal
import io
from core.database import get_db
from core.security import get_current_user, require_role, RoleChecker
from services.auth_service.models import User
from .schemas import (
    LedgerEntryResponse, LedgerQuery, LedgerSummary,
    AccountCreate, AccountResponse,
    JournalCreate, JournalResponse,
    TaxComponentCreate, TaxComponentResponse,
    InvoiceSequenceCreate, InvoiceSequenceResponse,
    AgingReport, PartyBalanceResponse,
    SyncQueueCreate, SyncQueueResponse,
    ExportRequest
)
from .service import (
    LedgerService, AccountService, JournalService,
    AgingService, TaxService, InvoiceSequenceService,
    ExportService, SyncService
)

router = APIRouter(prefix="/ledger", tags=["Ledger"])


@router.get("/entries")
async def query_ledger(
    event_type: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Query ledger entries (admin only)."""
    entries, total = LedgerService.get_entries(
        db,
        tenant_id=current_user.tenant_id,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        from_date=from_date,
        to_date=to_date,
        skip=skip,
        limit=limit
    )
    return {"entries": entries, "total": total, "skip": skip, "limit": limit}


@router.get("/entries/{entry_id}", response_model=LedgerEntryResponse)
async def get_ledger_entry(
    entry_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get specific ledger entry (admin only, tenant-scoped)."""
    entry = LedgerService.get_entry(db, entry_id, tenant_id=current_user.tenant_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Ledger entry not found")
    return entry


@router.get("/history/{entity_type}/{entity_id}", response_model=List[LedgerEntryResponse])
async def get_entity_history(
    entity_type: str,
    entity_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get complete history for an entity (admin only, tenant-scoped)."""
    entries = LedgerService.get_entity_history(
        db, entity_type, entity_id, tenant_id=current_user.tenant_id
    )
    return entries


@router.get("/summary", response_model=LedgerSummary)
async def get_ledger_summary(
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get ledger summary (admin only)."""
    summary = LedgerService.get_summary(db, tenant_id=current_user.tenant_id)
    return summary


@router.post("/export/csv")
async def export_ledger_csv(
    event_type: Optional[str] = None,
    entity_type: Optional[str] = None,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Export ledger entries to CSV."""
    entries, _ = LedgerService.get_entries(
        db,
        tenant_id=current_user.tenant_id,
        event_type=event_type,
        entity_type=entity_type,
        from_date=from_date,
        to_date=to_date,
        limit=10000
    )
    csv_content = ExportService.export_ledger_csv(entries)
    
    return StreamingResponse(
        io.StringIO(csv_content),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=ledger_export.csv"}
    )


@router.post("/export/json")
async def export_ledger_json(
    event_type: Optional[str] = None,
    entity_type: Optional[str] = None,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Export ledger entries to JSON."""
    entries, _ = LedgerService.get_entries(
        db,
        tenant_id=current_user.tenant_id,
        event_type=event_type,
        entity_type=entity_type,
        from_date=from_date,
        to_date=to_date,
        limit=10000
    )
    json_content = ExportService.export_ledger_json(entries)
    
    return Response(
        content=json_content,
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=ledger_export.json"}
    )


@router.post("/export/gstr1")
async def export_gstr1(
    gstin: str,
    from_date: datetime,
    to_date: datetime,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Export GSTR-1 format data."""
    data = ExportService.export_gstr1(db, gstin, from_date, to_date, current_user.tenant_id)
    return data


accounts_router = APIRouter(prefix="/accounts", tags=["Chart of Accounts"])


@accounts_router.post("", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
async def create_account(
    data: AccountCreate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a new account in the chart of accounts."""
    try:
        account = AccountService.create_account(db, data, tenant_id=current_user.tenant_id)
        return account
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@accounts_router.get("", response_model=List[AccountResponse])
async def list_accounts(
    account_type: Optional[str] = None,
    active_only: bool = True,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List all accounts in the chart of accounts."""
    accounts = AccountService.get_accounts(
        db, tenant_id=current_user.tenant_id, account_type=account_type, active_only=active_only
    )
    return accounts


journals_router = APIRouter(prefix="/journals", tags=["Journal Entries"])


@journals_router.post("", response_model=JournalResponse, status_code=status.HTTP_201_CREATED)
async def create_journal(
    data: JournalCreate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a new journal entry."""
    try:
        journal = JournalService.create_journal(
            db, data, tenant_id=current_user.tenant_id, created_by=current_user.id
        )
        return journal
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@journals_router.get("")
async def list_journals(
    status: Optional[str] = None,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List journal entries."""
    journals, total = JournalService.get_journals(
        db, tenant_id=current_user.tenant_id, status=status,
        from_date=from_date, to_date=to_date, skip=skip, limit=limit
    )
    return {"journals": journals, "total": total, "skip": skip, "limit": limit}


@journals_router.post("/{journal_id}/post", response_model=JournalResponse)
async def post_journal(
    journal_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Post a journal entry and update account balances (tenant-scoped)."""
    try:
        journal = JournalService.post_journal(
            db, journal_id, posted_by=current_user.id, tenant_id=current_user.tenant_id
        )
        return journal
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@journals_router.post("/{journal_id}/void", response_model=JournalResponse)
async def void_journal(
    journal_id: int,
    reason: str,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Void a journal entry and reverse account balances (tenant-scoped)."""
    try:
        journal = JournalService.void_journal(
            db, journal_id, voided_by=current_user.id, reason=reason, tenant_id=current_user.tenant_id
        )
        return journal
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


aging_router = APIRouter(prefix="/aging", tags=["Aging Reports"])


@aging_router.get("/report/{party_type}")
async def get_aging_report(
    party_type: str,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get aging report for retailers or suppliers."""
    if party_type not in ["retailer", "supplier"]:
        raise HTTPException(status_code=400, detail="party_type must be 'retailer' or 'supplier'")
    
    report = AgingService.get_aging_report(db, party_type, tenant_id=current_user.tenant_id)
    return report


@aging_router.post("/calculate")
async def calculate_aging(
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Recalculate aging buckets for all parties."""
    result = AgingService.calculate_aging_buckets(db, tenant_id=current_user.tenant_id)
    return result


@aging_router.get("/balance/{party_type}/{party_id}", response_model=PartyBalanceResponse)
async def get_party_balance(
    party_type: str,
    party_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get balance for a specific party."""
    balance = AgingService.get_or_create_party_balance(
        db, party_type, party_id, tenant_id=current_user.tenant_id
    )
    return balance


tax_router = APIRouter(prefix="/tax", tags=["Tax Components"])


@tax_router.post("", response_model=TaxComponentResponse, status_code=status.HTTP_201_CREATED)
async def create_tax_component(
    data: TaxComponentCreate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a new tax component."""
    try:
        tax = TaxService.create_tax_component(db, data, tenant_id=current_user.tenant_id)
        return tax
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@tax_router.get("", response_model=List[TaxComponentResponse])
async def list_tax_components(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all active tax components."""
    taxes = TaxService.get_tax_components(db, tenant_id=current_user.tenant_id)
    return taxes


sequence_router = APIRouter(prefix="/sequences", tags=["Invoice Sequences"])


@sequence_router.post("", response_model=InvoiceSequenceResponse, status_code=status.HTTP_201_CREATED)
async def create_sequence(
    data: InvoiceSequenceCreate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Create or update invoice number sequence for a supplier (explicit opt-in).
    
    This endpoint explicitly enables sequential invoice numbering for a supplier.
    Suppliers without a configured sequence will use timestamp-based invoice numbers.
    """
    sequence = InvoiceSequenceService.create_sequence(
        db, 
        supplier_id=data.supplier_id, 
        tenant_id=current_user.tenant_id,
        prefix=data.prefix,
        suffix=data.suffix,
        padding_length=data.padding_length or 5,
        fiscal_year=data.fiscal_year,
        reset_on_fiscal_year=data.reset_on_fiscal_year
    )
    return sequence


@sequence_router.get("/{supplier_id}", response_model=Optional[InvoiceSequenceResponse])
async def get_sequence(
    supplier_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get invoice number sequence for a supplier (does not auto-create).
    
    Returns the sequence configuration if it exists, or 404 if supplier
    has not opted into sequential numbering.
    """
    sequence = InvoiceSequenceService.get_sequence(
        db, supplier_id, tenant_id=current_user.tenant_id
    )
    if not sequence:
        raise HTTPException(
            status_code=404, 
            detail="Supplier has not configured sequential invoice numbering. Use POST /sequences to enable."
        )
    return sequence


@sequence_router.get("/{supplier_id}/check")
async def check_sequence_enabled(
    supplier_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Check if a supplier has sequential numbering enabled."""
    has_sequence = InvoiceSequenceService.has_sequence(
        db, supplier_id, tenant_id=current_user.tenant_id
    )
    return {"supplier_id": supplier_id, "sequential_numbering_enabled": has_sequence}


@sequence_router.post("/{supplier_id}/next")
async def get_next_invoice_number(
    supplier_id: int,
    current_user: User = Depends(require_role([RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Get next invoice number for a supplier.
    
    Returns the next sequential number if configured, or null if supplier
    has not opted into sequential numbering.
    """
    number = InvoiceSequenceService.get_next_invoice_number(
        db, supplier_id, tenant_id=current_user.tenant_id
    )
    if number is None:
        return {"invoice_number": None, "message": "Sequential numbering not configured for this supplier"}
    return {"invoice_number": number}


sync_router = APIRouter(prefix="/sync", tags=["Offline Sync"])


@sync_router.post("/queue", response_model=SyncQueueResponse, status_code=status.HTTP_201_CREATED)
async def queue_sync_item(
    data: SyncQueueCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Queue an offline operation for sync."""
    item = SyncService.queue_sync(
        db, data, user_id=current_user.id, tenant_id=current_user.tenant_id
    )
    return item


@sync_router.get("/pending", response_model=List[SyncQueueResponse])
async def get_pending_syncs(
    device_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get pending sync items for the current user (tenant-scoped)."""
    items = SyncService.get_pending_syncs(
        db, user_id=current_user.id, device_id=device_id, tenant_id=current_user.tenant_id
    )
    return items


@sync_router.post("/process")
async def process_sync_queue(
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Process pending sync items (admin only)."""
    result = SyncService.process_sync_queue(db, tenant_id=current_user.tenant_id)
    return result
