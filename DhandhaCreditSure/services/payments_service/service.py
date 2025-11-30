from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional, List
import uuid
from core.event_bus import event_bus, EventTopics
from core.logging_config import get_logger
from services.invoice_service.models import Invoice, InvoiceStatus
from services.guarantee_engine.service import GuaranteeEngine
from .models import Payment, PaymentType, PaymentStatus

logger = get_logger(__name__)


class PaymentsService:
    """
    Payments Service
    
    MOCK IMPLEMENTATION for payment gateway integration.
    
    To replace with real payment gateway:
    1. Implement adapters in /adapters/payments/
    2. Replace mock methods with actual gateway API calls
    3. Handle webhooks for payment status updates
    """
    
    @staticmethod
    def create_payment(
        db: Session,
        payment_type: str,
        reference_id: int,
        reference_type: str,
        amount: float,
        payer_id: int = None,
        payee_id: int = None,
        payment_method: str = "bank_transfer",
        notes: str = None
    ) -> Payment:
        """Create a new payment record."""
        external_ref = f"PAY-{uuid.uuid4().hex[:12].upper()}"
        
        payment = Payment(
            payment_type=payment_type,
            reference_id=reference_id,
            reference_type=reference_type,
            payer_id=payer_id,
            payee_id=payee_id,
            amount=amount,
            payment_method=payment_method,
            external_reference=external_ref,
            notes=notes,
            status=PaymentStatus.PENDING.value
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)
        
        logger.info(f"Payment created: {payment.id}, type: {payment_type}, amount: {amount}")
        return payment
    
    @staticmethod
    def process_invoice_payment(db: Session, invoice_id: int, amount: float, payer_id: int) -> Payment:
        """Process payment for an invoice."""
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise ValueError("Invoice not found")
        
        if invoice.status == InvoiceStatus.PAID.value:
            raise ValueError("Invoice already paid")
        
        if amount < invoice.total_amount:
            raise ValueError(f"Partial payments not supported. Required: {invoice.total_amount}")
        
        payment = PaymentsService.create_payment(
            db,
            payment_type=PaymentType.INVOICE_PAYMENT.value,
            reference_id=invoice_id,
            reference_type="invoice",
            amount=amount,
            payer_id=payer_id,
            notes=f"Payment for invoice {invoice.invoice_number}"
        )
        
        payment.status = PaymentStatus.COMPLETED.value
        payment.completed_at = datetime.utcnow()
        payment.gateway_response = {"mock": True, "message": "Payment successful"}
        
        invoice.status = InvoiceStatus.PAID.value
        invoice.paid_date = datetime.utcnow()
        
        try:
            GuaranteeEngine.release_exposure(db, invoice_id)
        except ValueError:
            pass
        
        db.commit()
        db.refresh(payment)
        
        event_bus.publish(EventTopics.PAYMENT_RECEIVED, {
            "payment_id": payment.id,
            "invoice_id": invoice_id,
            "retailer_id": invoice.retailer_id,
            "amount": amount
        })
        
        logger.info(f"Invoice payment processed: {payment.id} for invoice {invoice_id}")
        return payment
    
    @staticmethod
    def process_supplier_payout(
        db: Session, 
        supplier_id: int, 
        amount: float, 
        reference_id: int,
        reference_type: str = "guarantee_event"
    ) -> Payment:
        """Process payout to supplier."""
        payment = PaymentsService.create_payment(
            db,
            payment_type=PaymentType.SUPPLIER_PAYOUT.value,
            reference_id=reference_id,
            reference_type=reference_type,
            amount=amount,
            payee_id=supplier_id,
            notes=f"Supplier payout for {reference_type} {reference_id}"
        )
        
        payment.status = PaymentStatus.COMPLETED.value
        payment.completed_at = datetime.utcnow()
        payment.gateway_response = {"mock": True, "message": "Payout successful"}
        
        db.commit()
        db.refresh(payment)
        
        event_bus.publish(EventTopics.PAYOUT_COMPLETED, {
            "payment_id": payment.id,
            "supplier_id": supplier_id,
            "amount": amount,
            "reference_type": reference_type
        })
        
        logger.info(f"Supplier payout processed: {payment.id} to supplier {supplier_id}")
        return payment
    
    @staticmethod
    def handle_callback(db: Session, external_reference: str, status: str, gateway_response: dict = None) -> Payment:
        """Handle payment gateway callback."""
        payment = db.query(Payment).filter(
            Payment.external_reference == external_reference
        ).first()
        if not payment:
            raise ValueError("Payment not found")
        
        if status == "success":
            payment.status = PaymentStatus.COMPLETED.value
            payment.completed_at = datetime.utcnow()
        elif status == "failed":
            payment.status = PaymentStatus.FAILED.value
            payment.failed_at = datetime.utcnow()
            payment.failure_reason = gateway_response.get("error", "Unknown error") if gateway_response else "Unknown error"
        
        payment.gateway_response = gateway_response
        db.commit()
        db.refresh(payment)
        
        logger.info(f"Payment callback processed: {payment.id}, status: {status}")
        return payment
    
    @staticmethod
    def get_payment(db: Session, payment_id: int) -> Optional[Payment]:
        """Get payment by ID."""
        return db.query(Payment).filter(Payment.id == payment_id).first()
    
    @staticmethod
    def get_payments(
        db: Session, 
        payment_type: str = None, 
        status: str = None,
        skip: int = 0, 
        limit: int = 100
    ) -> List[Payment]:
        """Get payments with optional filters."""
        query = db.query(Payment)
        if payment_type:
            query = query.filter(Payment.payment_type == payment_type)
        if status:
            query = query.filter(Payment.status == status)
        return query.order_by(Payment.initiated_at.desc()).offset(skip).limit(limit).all()
    
    @staticmethod
    def get_payment_summary(db: Session) -> dict:
        """Get payment summary."""
        payments = db.query(Payment).all()
        
        completed = [p for p in payments if p.status == PaymentStatus.COMPLETED.value]
        pending = [p for p in payments if p.status == PaymentStatus.PENDING.value]
        failed = [p for p in payments if p.status == PaymentStatus.FAILED.value]
        
        return {
            "total_payments": len(payments),
            "total_amount": sum(p.amount for p in payments),
            "completed_amount": sum(p.amount for p in completed),
            "pending_amount": sum(p.amount for p in pending),
            "failed_count": len(failed)
        }
