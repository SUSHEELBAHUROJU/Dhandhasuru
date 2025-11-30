from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple
import uuid
from core.event_bus import event_bus, EventTopics
from core.logging_config import get_logger
from core.config import settings
from services.kyc_service.models import Retailer, Supplier, KYCStatus
from services.credit_scoring_service.models import CreditLimit
from services.ledger_service.service import InvoiceSequenceService
from .models import Invoice, InvoiceStatus, PaymentMode, InvoicePayment, InvoiceStatusHistory
from .schemas import InvoiceCreate, InvoiceUpdate

logger = get_logger(__name__)


VALID_TRANSITIONS: Dict[str, List[str]] = {
    InvoiceStatus.DRAFT.value: [InvoiceStatus.ISSUED.value, InvoiceStatus.CANCELLED.value],
    InvoiceStatus.ISSUED.value: [InvoiceStatus.DISPATCHED.value, InvoiceStatus.PENDING.value, InvoiceStatus.CANCELLED.value, InvoiceStatus.DISPUTED.value],
    InvoiceStatus.DISPATCHED.value: [InvoiceStatus.PENDING.value, InvoiceStatus.ACTIVE.value, InvoiceStatus.CANCELLED.value, InvoiceStatus.DISPUTED.value],
    InvoiceStatus.PENDING.value: [InvoiceStatus.ACTIVE.value, InvoiceStatus.DUE.value, InvoiceStatus.PAID.value, InvoiceStatus.PARTIALLY_PAID.value, InvoiceStatus.DISPUTED.value, InvoiceStatus.CANCELLED.value],
    InvoiceStatus.ACTIVE.value: [InvoiceStatus.DUE.value, InvoiceStatus.OVERDUE.value, InvoiceStatus.PAID.value, InvoiceStatus.PARTIALLY_PAID.value, InvoiceStatus.DISPUTED.value],
    InvoiceStatus.DUE.value: [InvoiceStatus.OVERDUE.value, InvoiceStatus.PAID.value, InvoiceStatus.PARTIALLY_PAID.value, InvoiceStatus.DISPUTED.value],
    InvoiceStatus.OVERDUE.value: [InvoiceStatus.PAID.value, InvoiceStatus.PARTIALLY_PAID.value, InvoiceStatus.DEFAULTED.value, InvoiceStatus.DISPUTED.value],
    InvoiceStatus.PARTIALLY_PAID.value: [InvoiceStatus.PAID.value, InvoiceStatus.OVERDUE.value, InvoiceStatus.DEFAULTED.value, InvoiceStatus.DISPUTED.value],
    InvoiceStatus.DISPUTED.value: [InvoiceStatus.PENDING.value, InvoiceStatus.ACTIVE.value, InvoiceStatus.CLOSED.value, InvoiceStatus.CANCELLED.value],
    InvoiceStatus.DEFAULTED.value: [InvoiceStatus.PAID.value, InvoiceStatus.CLOSED.value],
    InvoiceStatus.PAID.value: [InvoiceStatus.CLOSED.value],
    InvoiceStatus.CLOSED.value: [],
    InvoiceStatus.CANCELLED.value: [],
}


class InvoiceStateMachine:
    """Handles invoice status transitions with validation."""
    
    @staticmethod
    def can_transition(current_status: str, new_status: str) -> bool:
        """Check if a status transition is valid."""
        valid_next_states = VALID_TRANSITIONS.get(current_status, [])
        return new_status in valid_next_states
    
    @staticmethod
    def get_valid_transitions(current_status: str) -> List[str]:
        """Get list of valid next statuses."""
        return VALID_TRANSITIONS.get(current_status, [])
    
    @staticmethod
    def validate_transition(
        invoice: Invoice,
        new_status: str,
        user_id: int = None
    ) -> Tuple[bool, Optional[str]]:
        """Validate a transition with business rules."""
        current = invoice.status
        
        if not InvoiceStateMachine.can_transition(current, new_status):
            return False, f"Invalid transition from {current} to {new_status}"
        
        if new_status == InvoiceStatus.DISPATCHED.value:
            pass
        
        if new_status == InvoiceStatus.ACTIVE.value:
            if not invoice.pod_url:
                return False, "POD must be uploaded before activating invoice"
        
        if new_status == InvoiceStatus.PAID.value:
            if invoice.amount_due and invoice.amount_due > 0.01:
                return False, f"Outstanding amount of {invoice.amount_due} must be paid first"
        
        if new_status == InvoiceStatus.DISPUTED.value:
            pass
        
        return True, None
    
    @staticmethod
    def execute_transition(
        db: Session,
        invoice: Invoice,
        new_status: str,
        user_id: int = None,
        reason: str = None,
        tenant_id: int = None
    ) -> Invoice:
        """Execute a validated status transition."""
        is_valid, error_msg = InvoiceStateMachine.validate_transition(invoice, new_status, user_id)
        if not is_valid:
            raise ValueError(error_msg)
        
        old_status = invoice.status
        invoice.previous_status = old_status
        invoice.status = new_status
        
        now = datetime.utcnow()
        if new_status == InvoiceStatus.ISSUED.value:
            invoice.issue_date = now
        elif new_status == InvoiceStatus.DISPATCHED.value:
            invoice.dispatch_date = now
        elif new_status == InvoiceStatus.PAID.value:
            invoice.paid_date = now
            invoice.amount_due = 0.0
        elif new_status == InvoiceStatus.CLOSED.value:
            invoice.closed_date = now
        elif new_status == InvoiceStatus.DISPUTED.value:
            invoice.dispute_raised_at = now
            invoice.dispute_reason = reason
        
        history = InvoiceStatusHistory(
            tenant_id=tenant_id or invoice.tenant_id,
            invoice_id=invoice.id,
            old_status=old_status,
            new_status=new_status,
            changed_by=user_id,
            reason=reason
        )
        db.add(history)
        
        db.commit()
        db.refresh(invoice)
        
        InvoiceStateMachine._emit_status_event(invoice, old_status, new_status)
        
        logger.info(
            f"Invoice {invoice.invoice_number} transitioned: {old_status} -> {new_status}"
            + (f" by user {user_id}" if user_id else "")
        )
        
        return invoice
    
    @staticmethod
    def _emit_status_event(invoice: Invoice, old_status: str, new_status: str):
        """Emit appropriate event for status change."""
        event_data = {
            "invoice_id": invoice.id,
            "invoice_number": invoice.invoice_number,
            "supplier_id": invoice.supplier_id,
            "retailer_id": invoice.retailer_id,
            "amount": invoice.total_amount,
            "old_status": old_status,
            "new_status": new_status
        }
        
        if new_status == InvoiceStatus.DISPATCHED.value:
            event_bus.publish("invoice.dispatched", event_data)
        elif new_status == InvoiceStatus.ACTIVE.value:
            event_bus.publish("invoice.activated", event_data)
        elif new_status == InvoiceStatus.DUE.value:
            event_bus.publish("invoice.due", event_data)
        elif new_status == InvoiceStatus.OVERDUE.value:
            event_bus.publish("invoice.overdue", event_data)
        elif new_status == InvoiceStatus.PAID.value:
            event_bus.publish("invoice.paid", event_data)
        elif new_status == InvoiceStatus.DEFAULTED.value:
            event_bus.publish(EventTopics.INVOICE_DUE, event_data)
        elif new_status == InvoiceStatus.DISPUTED.value:
            event_bus.publish("invoice.disputed", event_data)
        elif new_status == InvoiceStatus.CLOSED.value:
            event_bus.publish("invoice.closed", event_data)


class InvoiceService:
    
    @staticmethod
    def generate_invoice_number(
        db: Session = None,
        tenant_id: int = None, 
        supplier_id: int = None,
        use_sequence: bool = True
    ) -> str:
        """Generate unique invoice number using configurable supplier sequence.
        
        If use_sequence is True and db is provided, checks if the supplier has
        a configured sequence via InvoiceSequenceService. Only suppliers that
        have explicitly configured a sequence will use sequential numbering.
        
        Suppliers without a configured sequence get timestamp-based numbers,
        providing a clean opt-in mechanism for sequential numbering.
        """
        if use_sequence and db and supplier_id:
            try:
                seq_number = InvoiceSequenceService.get_next_invoice_number(
                    db, supplier_id, tenant_id
                )
                if seq_number:
                    return seq_number
            except Exception as e:
                logger.warning(f"Failed to get sequence number, using fallback: {e}")
        
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        unique_id = str(uuid.uuid4())[:8].upper()
        prefix = "INV"
        if tenant_id and supplier_id:
            prefix = f"T{tenant_id}S{supplier_id}"
        return f"{prefix}-{timestamp}-{unique_id}"
    
    @staticmethod
    def create_invoice(
        db: Session, 
        supplier_id: int, 
        data: InvoiceCreate,
        tenant_id: int = None,
        as_draft: bool = False
    ) -> Invoice:
        """Create a new invoice with tenant isolation."""
        supplier_query = db.query(Supplier).filter(Supplier.id == supplier_id)
        if tenant_id:
            supplier_query = supplier_query.filter(Supplier.tenant_id == tenant_id)
        supplier = supplier_query.first()
        if not supplier:
            raise ValueError("Supplier not found or access denied")
        
        retailer_query = db.query(Retailer).filter(Retailer.id == data.retailer_id)
        if tenant_id:
            retailer_query = retailer_query.filter(Retailer.tenant_id == tenant_id)
        retailer = retailer_query.first()
        if not retailer:
            raise ValueError("Retailer not found or access denied")
        
        if not as_draft and retailer.kyc_status != KYCStatus.APPROVED.value:
            raise ValueError("Retailer KYC not approved")
        
        if data.payment_mode == PaymentMode.PLATFORM_CREDIT.value:
            credit_query = db.query(CreditLimit).filter(CreditLimit.retailer_id == data.retailer_id)
            if tenant_id:
                credit_query = credit_query.filter(CreditLimit.tenant_id == tenant_id)
            credit_limit = credit_query.first()
            
            if not credit_limit:
                raise ValueError("Retailer has no credit limit assigned")
            
            total_amount = data.amount + data.tax_amount
            if not as_draft and credit_limit.limit_available < total_amount:
                raise ValueError(
                    f"Insufficient credit. Available: {credit_limit.limit_available}, Required: {total_amount}"
                )
        
        total_amount = data.amount + data.tax_amount
        initial_status = InvoiceStatus.DRAFT.value if as_draft else InvoiceStatus.PENDING.value
        
        invoice = Invoice(
            tenant_id=tenant_id,
            invoice_number=InvoiceService.generate_invoice_number(db, tenant_id, supplier_id),
            supplier_id=supplier_id,
            retailer_id=data.retailer_id,
            amount=data.amount,
            tax_amount=data.tax_amount,
            total_amount=total_amount,
            amount_due=total_amount,
            payment_mode=data.payment_mode,
            due_date=data.due_date,
            description=data.description,
            items=data.items,
            hsn_codes=getattr(data, 'hsn_codes', None),
            tax_breakdown=getattr(data, 'tax_breakdown', None),
            place_of_supply=getattr(data, 'place_of_supply', None),
            is_igst=getattr(data, 'is_igst', 0),
            status=initial_status
        )
        db.add(invoice)
        db.flush()
        
        history = InvoiceStatusHistory(
            tenant_id=tenant_id,
            invoice_id=invoice.id,
            old_status=None,
            new_status=initial_status,
            reason="Invoice created"
        )
        db.add(history)
        db.commit()
        db.refresh(invoice)
        
        event_bus.publish(EventTopics.INVOICE_CREATED, {
            "invoice_id": invoice.id,
            "invoice_number": invoice.invoice_number,
            "supplier_id": supplier_id,
            "retailer_id": data.retailer_id,
            "tenant_id": tenant_id,
            "amount": total_amount,
            "payment_mode": data.payment_mode,
            "due_date": invoice.due_date.isoformat(),
            "status": initial_status
        })
        
        logger.info(f"Invoice created: {invoice.invoice_number} for amount {total_amount} (tenant: {tenant_id})")
        return invoice
    
    @staticmethod
    def get_invoice(db: Session, invoice_id: int, tenant_id: int = None) -> Optional[Invoice]:
        """Get invoice by ID with tenant isolation."""
        query = db.query(Invoice).filter(Invoice.id == invoice_id)
        if tenant_id:
            query = query.filter(Invoice.tenant_id == tenant_id)
        return query.first()
    
    @staticmethod
    def get_invoice_by_number(db: Session, invoice_number: str, tenant_id: int = None) -> Optional[Invoice]:
        """Get invoice by invoice number with tenant isolation."""
        query = db.query(Invoice).filter(Invoice.invoice_number == invoice_number)
        if tenant_id:
            query = query.filter(Invoice.tenant_id == tenant_id)
        return query.first()
    
    @staticmethod
    def get_invoices(
        db: Session,
        supplier_id: int = None,
        retailer_id: int = None,
        status: str = None,
        skip: int = 0,
        limit: int = 100,
        tenant_id: int = None
    ) -> List[Invoice]:
        """Get invoices with optional filters and tenant isolation."""
        query = db.query(Invoice)
        
        if tenant_id:
            query = query.filter(Invoice.tenant_id == tenant_id)
        if supplier_id:
            query = query.filter(Invoice.supplier_id == supplier_id)
        if retailer_id:
            query = query.filter(Invoice.retailer_id == retailer_id)
        if status:
            query = query.filter(Invoice.status == status)
        
        return query.order_by(Invoice.created_at.desc()).offset(skip).limit(limit).all()
    
    @staticmethod
    def transition_status(
        db: Session,
        invoice_id: int,
        new_status: str,
        user_id: int = None,
        reason: str = None,
        tenant_id: int = None
    ) -> Invoice:
        """Transition invoice to a new status using state machine."""
        invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id)
        if not invoice:
            raise ValueError("Invoice not found or access denied")
        
        return InvoiceStateMachine.execute_transition(
            db, invoice, new_status, user_id, reason, tenant_id
        )
    
    @staticmethod
    def get_valid_transitions(db: Session, invoice_id: int, tenant_id: int = None) -> Dict[str, Any]:
        """Get valid status transitions for an invoice."""
        invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id)
        if not invoice:
            raise ValueError("Invoice not found or access denied")
        
        return {
            "current_status": invoice.status,
            "valid_transitions": InvoiceStateMachine.get_valid_transitions(invoice.status)
        }
    
    @staticmethod
    def upload_pod(
        db: Session, 
        invoice_id: int, 
        pod_url: str,
        user_id: int = None,
        tenant_id: int = None
    ) -> Invoice:
        """Upload Proof of Delivery for an invoice with tenant isolation."""
        invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id)
        if not invoice:
            raise ValueError("Invoice not found or access denied")
        
        invoice.pod_url = pod_url
        invoice.pod_uploaded_at = datetime.utcnow()
        
        db.commit()
        db.refresh(invoice)
        
        if invoice.status in [InvoiceStatus.PENDING.value, InvoiceStatus.DISPATCHED.value]:
            try:
                invoice = InvoiceStateMachine.execute_transition(
                    db, invoice, InvoiceStatus.ACTIVE.value, user_id, "POD uploaded", tenant_id
                )
            except ValueError:
                pass
        
        logger.info(f"POD uploaded for invoice: {invoice.invoice_number}")
        return invoice
    
    @staticmethod
    def record_payment(
        db: Session,
        invoice_id: int,
        amount: float,
        payment_mode: str = None,
        payment_reference: str = None,
        payment_id: int = None,
        user_id: int = None,
        tenant_id: int = None
    ) -> Tuple[Invoice, InvoicePayment]:
        """Record a payment against an invoice with partial payment support."""
        invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id)
        if not invoice:
            raise ValueError("Invoice not found or access denied")
        
        if invoice.status in [InvoiceStatus.CANCELLED.value, InvoiceStatus.CLOSED.value]:
            raise ValueError(f"Cannot record payment for {invoice.status} invoice")
        
        if amount <= 0:
            raise ValueError("Payment amount must be positive")
        
        current_amount_due = invoice.amount_due if invoice.amount_due else invoice.total_amount
        if amount > current_amount_due + 0.01:
            raise ValueError(f"Payment amount ({amount}) exceeds amount due ({current_amount_due})")
        
        receipt_number = f"RCP-{invoice.invoice_number}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        
        payment = InvoicePayment(
            tenant_id=tenant_id,
            invoice_id=invoice_id,
            payment_id=payment_id,
            amount=amount,
            payment_date=datetime.utcnow(),
            payment_mode=payment_mode or invoice.payment_mode,
            payment_reference=payment_reference,
            receipt_number=receipt_number
        )
        db.add(payment)
        
        invoice.amount_paid = (invoice.amount_paid or 0) + amount
        invoice.amount_due = invoice.total_amount - invoice.amount_paid
        
        db.commit()
        db.refresh(invoice)
        db.refresh(payment)
        
        if invoice.amount_due <= 0.01:
            invoice = InvoiceStateMachine.execute_transition(
                db, invoice, InvoiceStatus.PAID.value, user_id, f"Fully paid via {receipt_number}", tenant_id
            )
        elif invoice.status not in [InvoiceStatus.PARTIALLY_PAID.value]:
            try:
                invoice = InvoiceStateMachine.execute_transition(
                    db, invoice, InvoiceStatus.PARTIALLY_PAID.value, user_id, f"Partial payment: {amount}", tenant_id
                )
            except ValueError:
                pass
        
        logger.info(f"Payment recorded for invoice {invoice.invoice_number}: {amount} (due: {invoice.amount_due})")
        return invoice, payment
    
    @staticmethod
    def get_payment_history(
        db: Session,
        invoice_id: int,
        tenant_id: int = None
    ) -> List[InvoicePayment]:
        """Get payment history for an invoice."""
        invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id)
        if not invoice:
            raise ValueError("Invoice not found or access denied")
        
        query = db.query(InvoicePayment).filter(InvoicePayment.invoice_id == invoice_id)
        if tenant_id:
            query = query.filter(InvoicePayment.tenant_id == tenant_id)
        
        return query.order_by(InvoicePayment.payment_date.asc()).all()
    
    @staticmethod
    def get_status_history(
        db: Session,
        invoice_id: int,
        tenant_id: int = None
    ) -> List[InvoiceStatusHistory]:
        """Get status change history for an invoice."""
        invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id)
        if not invoice:
            raise ValueError("Invoice not found or access denied")
        
        query = db.query(InvoiceStatusHistory).filter(InvoiceStatusHistory.invoice_id == invoice_id)
        if tenant_id:
            query = query.filter(InvoiceStatusHistory.tenant_id == tenant_id)
        
        return query.order_by(InvoiceStatusHistory.created_at.asc()).all()
    
    @staticmethod
    def mark_paid(
        db: Session, 
        invoice_id: int,
        user_id: int = None,
        tenant_id: int = None
    ) -> Invoice:
        """Mark an invoice as fully paid."""
        invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id)
        if not invoice:
            raise ValueError("Invoice not found or access denied")
        
        if invoice.status == InvoiceStatus.PAID.value:
            raise ValueError("Invoice already marked as paid")
        
        return InvoiceStateMachine.execute_transition(
            db, invoice, InvoiceStatus.PAID.value, user_id, "Manually marked as paid", tenant_id
        )
    
    @staticmethod
    def mark_defaulted(
        db: Session, 
        invoice_id: int,
        user_id: int = None,
        tenant_id: int = None
    ) -> Invoice:
        """Mark an invoice as defaulted."""
        invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id)
        if not invoice:
            raise ValueError("Invoice not found or access denied")
        
        return InvoiceStateMachine.execute_transition(
            db, invoice, InvoiceStatus.DEFAULTED.value, user_id, "Marked as defaulted", tenant_id
        )
    
    @staticmethod
    def raise_dispute(
        db: Session,
        invoice_id: int,
        reason: str,
        user_id: int = None,
        tenant_id: int = None
    ) -> Invoice:
        """Raise a dispute on an invoice."""
        invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id)
        if not invoice:
            raise ValueError("Invoice not found or access denied")
        
        return InvoiceStateMachine.execute_transition(
            db, invoice, InvoiceStatus.DISPUTED.value, user_id, reason, tenant_id
        )
    
    @staticmethod
    def resolve_dispute(
        db: Session,
        invoice_id: int,
        resolution: str,
        restore_to_status: str = None,
        user_id: int = None,
        tenant_id: int = None
    ) -> Invoice:
        """Resolve a dispute and transition to appropriate status."""
        invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id)
        if not invoice:
            raise ValueError("Invoice not found or access denied")
        
        if invoice.status != InvoiceStatus.DISPUTED.value:
            raise ValueError("Invoice is not in disputed status")
        
        invoice.dispute_resolved_at = datetime.utcnow()
        db.commit()
        
        target_status = restore_to_status or invoice.previous_status or InvoiceStatus.ACTIVE.value
        
        return InvoiceStateMachine.execute_transition(
            db, invoice, target_status, user_id, f"Dispute resolved: {resolution}", tenant_id
        )
    
    @staticmethod
    def cancel_invoice(
        db: Session,
        invoice_id: int,
        reason: str,
        user_id: int = None,
        tenant_id: int = None
    ) -> Invoice:
        """Cancel an invoice."""
        invoice = InvoiceService.get_invoice(db, invoice_id, tenant_id)
        if not invoice:
            raise ValueError("Invoice not found or access denied")
        
        return InvoiceStateMachine.execute_transition(
            db, invoice, InvoiceStatus.CANCELLED.value, user_id, reason, tenant_id
        )
    
    @staticmethod
    def get_overdue_invoices(db: Session, tenant_id: int = None) -> List[Invoice]:
        """Get all overdue invoices that haven't been processed."""
        now = datetime.utcnow()
        query = db.query(Invoice).filter(
            Invoice.due_date < now,
            Invoice.status.in_([
                InvoiceStatus.PENDING.value, 
                InvoiceStatus.ACTIVE.value, 
                InvoiceStatus.DUE.value,
                InvoiceStatus.OVERDUE.value,
                InvoiceStatus.PARTIALLY_PAID.value
            ])
        )
        if tenant_id:
            query = query.filter(Invoice.tenant_id == tenant_id)
        return query.all()
    
    @staticmethod
    def check_and_mark_overdue(db: Session, tenant_id: int = None) -> List[Invoice]:
        """Check and mark overdue invoices using state machine."""
        now = datetime.utcnow()
        query = db.query(Invoice).filter(
            Invoice.due_date < now,
            Invoice.status.in_([
                InvoiceStatus.PENDING.value, 
                InvoiceStatus.ACTIVE.value,
                InvoiceStatus.DUE.value
            ])
        )
        if tenant_id:
            query = query.filter(Invoice.tenant_id == tenant_id)
        
        invoices = query.all()
        updated = []
        
        for invoice in invoices:
            try:
                InvoiceStateMachine.execute_transition(
                    db, invoice, InvoiceStatus.OVERDUE.value, None, "Auto-marked overdue", tenant_id
                )
                updated.append(invoice)
            except ValueError as e:
                logger.warning(f"Could not mark invoice {invoice.invoice_number} as overdue: {e}")
        
        logger.info(f"Marked {len(updated)} invoices as overdue")
        return updated
    
    @staticmethod
    def get_supplier_summary(db: Session, supplier_id: int, tenant_id: int = None) -> dict:
        """Get invoice summary for a supplier with tenant isolation."""
        query = db.query(Invoice).filter(Invoice.supplier_id == supplier_id)
        if tenant_id:
            query = query.filter(Invoice.tenant_id == tenant_id)
        invoices = query.all()
        
        total_amount = sum(i.total_amount for i in invoices)
        pending_amount = sum(i.total_amount for i in invoices if i.status in [
            InvoiceStatus.PENDING.value, InvoiceStatus.ACTIVE.value, InvoiceStatus.DUE.value, InvoiceStatus.OVERDUE.value
        ])
        partially_paid_amount = sum(i.amount_paid or 0 for i in invoices if i.status == InvoiceStatus.PARTIALLY_PAID.value)
        paid_amount = sum(i.total_amount for i in invoices if i.status == InvoiceStatus.PAID.value)
        defaulted_amount = sum(i.total_amount for i in invoices if i.status == InvoiceStatus.DEFAULTED.value)
        disputed_amount = sum(i.total_amount for i in invoices if i.status == InvoiceStatus.DISPUTED.value)
        
        status_counts = {}
        for invoice in invoices:
            status_counts[invoice.status] = status_counts.get(invoice.status, 0) + 1
        
        return {
            "total_invoices": len(invoices),
            "total_amount": total_amount,
            "pending_amount": pending_amount,
            "partially_paid_amount": partially_paid_amount,
            "paid_amount": paid_amount,
            "defaulted_amount": defaulted_amount,
            "disputed_amount": disputed_amount,
            "status_counts": status_counts
        }
    
    @staticmethod
    def get_retailer_summary(db: Session, retailer_id: int, tenant_id: int = None) -> dict:
        """Get invoice summary for a retailer with tenant isolation."""
        query = db.query(Invoice).filter(Invoice.retailer_id == retailer_id)
        if tenant_id:
            query = query.filter(Invoice.tenant_id == tenant_id)
        invoices = query.all()
        
        total_amount = sum(i.total_amount for i in invoices)
        outstanding = sum(i.amount_due or 0 for i in invoices if i.status not in [
            InvoiceStatus.PAID.value, InvoiceStatus.CLOSED.value, InvoiceStatus.CANCELLED.value
        ])
        paid_amount = sum(i.amount_paid or 0 for i in invoices)
        overdue_amount = sum(i.amount_due or 0 for i in invoices if i.status == InvoiceStatus.OVERDUE.value)
        
        return {
            "total_invoices": len(invoices),
            "total_amount": total_amount,
            "outstanding_amount": outstanding,
            "paid_amount": paid_amount,
            "overdue_amount": overdue_amount
        }
