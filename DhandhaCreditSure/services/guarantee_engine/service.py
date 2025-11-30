from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError
from datetime import datetime
from typing import Optional, List, Dict, Any
from decimal import Decimal
from core.event_bus import event_bus, EventTopics
from core.logging_config import get_logger
from core.config import settings
from services.invoice_service.models import Invoice, InvoiceStatus, PaymentMode
from services.credit_scoring_service.service import CreditScoringService
from services.credit_scoring_service.models import CreditLimit
from .models import (
    Exposure, GuaranteeEvent, ExposureStatus, GuaranteeStatus, 
    RetailerBlock, SupplierBlock, PayoutSettlement, SettlementFeeConfig,
    RecoveryRecord, PayoutReversal, SettlementStatus, RecoveryType
)

logger = get_logger(__name__)


class DefaultFeeRates:
    """Default fee rates when no config exists."""
    PLATFORM_FEE_PCT = 2.0
    PROCESSING_FEE_PCT = 0.5
    GST_PCT = 18.0
    MIN_PLATFORM_FEE = 50.0
    MAX_PLATFORM_FEE = None


class GuaranteeEngine:
    """
    Guarantee Engine
    
    Handles:
    - Exposure reservation when invoice is created with platform_credit
    - Credit limit reduction
    - Guarantee activation on default
    - Payout triggers to suppliers
    - Exposure release on payment
    """
    
    @staticmethod
    def reserve_exposure(
        db: Session, 
        invoice_id: int,
        tenant_id: int
    ) -> Exposure:
        """Reserve exposure for a platform_credit invoice with pessimistic locking.
        
        Uses SELECT FOR UPDATE on the invoice and credit limit to prevent
        race conditions when multiple requests try to reserve exposure.
        
        Args:
            db: Database session
            invoice_id: Invoice ID
            tenant_id: Tenant ID for isolation (REQUIRED - enforces strict tenant isolation)
            
        Raises:
            ValueError: If tenant_id is not provided or resources don't belong to tenant
        """
        if not tenant_id:
            raise ValueError("tenant_id is required for exposure reservation")
        
        invoice = db.query(Invoice).filter(
            Invoice.id == invoice_id,
            Invoice.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not invoice:
            raise ValueError("Invoice not found or does not belong to this tenant")
        
        if invoice.payment_mode != PaymentMode.PLATFORM_CREDIT.value:
            raise ValueError("Exposure reservation only for platform_credit invoices")
        
        existing = db.query(Exposure).filter(
            Exposure.invoice_id == invoice_id,
            Exposure.tenant_id == tenant_id
        ).first()
        if existing:
            raise ValueError("Exposure already reserved for this invoice")
        
        if GuaranteeEngine.is_retailer_blocked(db, invoice.retailer_id, tenant_id):
            raise ValueError("Retailer is blocked from new credit reservations")
        
        if GuaranteeEngine.is_supplier_blocked(db, invoice.supplier_id, tenant_id):
            raise ValueError("Supplier is blocked from new credit reservations")
        
        CreditScoringService.update_utilized_limit(
            db, invoice.retailer_id, invoice.total_amount, 
            tenant_id=tenant_id, use_lock=True
        )
        
        exposure = Exposure(
            tenant_id=tenant_id,
            invoice_id=invoice_id,
            retailer_id=invoice.retailer_id,
            supplier_id=invoice.supplier_id,
            amount_reserved=invoice.total_amount,
            status=ExposureStatus.RESERVED.value,
            lock_version=1
        )
        db.add(exposure)
        
        invoice.status = InvoiceStatus.ACTIVE.value
        
        db.commit()
        db.refresh(exposure)
        
        event_bus.publish(EventTopics.EXPOSURE_RESERVED, {
            "exposure_id": exposure.id,
            "invoice_id": invoice_id,
            "retailer_id": invoice.retailer_id,
            "supplier_id": invoice.supplier_id,
            "amount": float(exposure.amount_reserved),
            "tenant_id": tenant_id
        })
        
        logger.info(
            f"Exposure reserved: {exposure.id} for invoice {invoice_id}, "
            f"amount {exposure.amount_reserved}, tenant {tenant_id}"
        )
        return exposure
    
    @staticmethod
    def is_retailer_blocked(db: Session, retailer_id: int, tenant_id: int = None) -> bool:
        """Check if retailer has an active hard block."""
        query = db.query(RetailerBlock).filter(
            RetailerBlock.retailer_id == retailer_id,
            RetailerBlock.is_active == 1,
            RetailerBlock.block_type == "hard"
        )
        if tenant_id:
            query = query.filter(RetailerBlock.tenant_id == tenant_id)
        return query.first() is not None
    
    @staticmethod
    def is_supplier_blocked(db: Session, supplier_id: int, tenant_id: int = None) -> bool:
        """Check if supplier has an active hard block."""
        query = db.query(SupplierBlock).filter(
            SupplierBlock.supplier_id == supplier_id,
            SupplierBlock.is_active == 1,
            SupplierBlock.block_type == "hard"
        )
        if tenant_id:
            query = query.filter(SupplierBlock.tenant_id == tenant_id)
        return query.first() is not None
    
    @staticmethod
    def release_exposure(
        db: Session, 
        invoice_id: int,
        tenant_id: int
    ) -> Exposure:
        """Release exposure when payment is received with pessimistic locking.
        
        Uses SELECT FOR UPDATE to prevent race conditions.
        Enforces strict tenant isolation.
        
        Args:
            db: Database session
            invoice_id: Invoice ID
            tenant_id: Tenant ID (REQUIRED - enforces strict tenant isolation)
        """
        if not tenant_id:
            raise ValueError("tenant_id is required for exposure release")
        
        exposure = db.query(Exposure).filter(
            Exposure.invoice_id == invoice_id,
            Exposure.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not exposure:
            raise ValueError("Exposure not found or does not belong to this tenant")
        
        if exposure.status not in [ExposureStatus.RESERVED.value, ExposureStatus.ACTIVE.value]:
            raise ValueError(f"Cannot release exposure in status: {exposure.status}")
        
        invoice = db.query(Invoice).filter(
            Invoice.id == invoice_id,
            Invoice.tenant_id == tenant_id
        ).first()
        
        if not invoice:
            raise ValueError("Invoice not found or does not belong to this tenant")
        
        CreditScoringService.release_utilized_limit(
            db, invoice.retailer_id, exposure.amount_reserved,
            tenant_id=tenant_id, use_lock=True
        )
        
        exposure.status = ExposureStatus.RELEASED.value
        exposure.released_at = datetime.utcnow()
        exposure.lock_version += 1
        
        db.commit()
        db.refresh(exposure)
        
        event_bus.publish(EventTopics.EXPOSURE_RELEASED, {
            "exposure_id": exposure.id,
            "invoice_id": invoice_id,
            "retailer_id": exposure.retailer_id,
            "amount": float(exposure.amount_reserved),
            "tenant_id": tenant_id
        })
        
        logger.info(f"Exposure released: {exposure.id} for invoice {invoice_id}, tenant {tenant_id}")
        return exposure
    
    @staticmethod
    def activate_guarantee(
        db: Session, 
        invoice_id: int, 
        tenant_id: int,
        notes: str = None
    ) -> GuaranteeEvent:
        """Activate guarantee when retailer defaults with pessimistic locking.
        
        Enforces strict tenant isolation.
        
        Args:
            db: Database session
            invoice_id: Invoice ID
            tenant_id: Tenant ID (REQUIRED - enforces strict tenant isolation)
            notes: Optional notes for the guarantee event
        """
        if not tenant_id:
            raise ValueError("tenant_id is required for guarantee activation")
        
        invoice = db.query(Invoice).filter(
            Invoice.id == invoice_id,
            Invoice.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not invoice:
            raise ValueError("Invoice not found or does not belong to this tenant")
        
        exposure = db.query(Exposure).filter(
            Exposure.invoice_id == invoice_id,
            Exposure.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not exposure:
            raise ValueError("No exposure found for this invoice")
        
        if exposure.status == ExposureStatus.ACTIVATED.value:
            raise ValueError("Guarantee already activated for this invoice")
        
        existing_guarantee = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.invoice_id == invoice_id,
            GuaranteeEvent.tenant_id == tenant_id
        ).first()
        if existing_guarantee:
            raise ValueError("Guarantee event already exists for this invoice")
        
        exposure.status = ExposureStatus.ACTIVATED.value
        exposure.activated_at = datetime.utcnow()
        exposure.lock_version += 1
        
        invoice.status = InvoiceStatus.DEFAULTED.value
        
        guarantee_event = GuaranteeEvent(
            tenant_id=tenant_id,
            exposure_id=exposure.id,
            invoice_id=invoice_id,
            retailer_id=exposure.retailer_id,
            supplier_id=exposure.supplier_id,
            payout_amount=exposure.amount_reserved,
            status=GuaranteeStatus.ACTIVATED.value,
            notes=notes
        )
        db.add(guarantee_event)
        db.commit()
        db.refresh(guarantee_event)
        
        event_bus.publish(EventTopics.GUARANTEE_ACTIVATED, {
            "guarantee_event_id": guarantee_event.id,
            "exposure_id": exposure.id,
            "invoice_id": invoice_id,
            "retailer_id": exposure.retailer_id,
            "supplier_id": exposure.supplier_id,
            "payout_amount": float(guarantee_event.payout_amount),
            "tenant_id": tenant_id
        })
        
        logger.info(
            f"Guarantee activated: {guarantee_event.id} for invoice {invoice_id}, "
            f"payout {guarantee_event.payout_amount}, tenant {tenant_id}"
        )
        return guarantee_event
    
    @staticmethod
    def initiate_payout(db: Session, guarantee_event_id: int, payout_reference: str) -> GuaranteeEvent:
        """Initiate payout to supplier."""
        guarantee_event = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.id == guarantee_event_id
        ).first()
        if not guarantee_event:
            raise ValueError("Guarantee event not found")
        
        if guarantee_event.status != GuaranteeStatus.ACTIVATED.value:
            raise ValueError(f"Cannot initiate payout for status: {guarantee_event.status}")
        
        guarantee_event.status = GuaranteeStatus.PAYOUT_INITIATED.value
        guarantee_event.payout_reference = payout_reference
        guarantee_event.payout_initiated_at = datetime.utcnow()
        
        db.commit()
        db.refresh(guarantee_event)
        
        event_bus.publish(EventTopics.PAYOUT_INITIATED, {
            "guarantee_event_id": guarantee_event.id,
            "supplier_id": guarantee_event.supplier_id,
            "payout_amount": guarantee_event.payout_amount,
            "payout_reference": payout_reference
        })
        
        logger.info(f"Payout initiated: {guarantee_event_id}, ref: {payout_reference}")
        return guarantee_event
    
    @staticmethod
    def complete_payout(db: Session, guarantee_event_id: int) -> GuaranteeEvent:
        """Mark payout as completed."""
        guarantee_event = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.id == guarantee_event_id
        ).first()
        if not guarantee_event:
            raise ValueError("Guarantee event not found")
        
        guarantee_event.status = GuaranteeStatus.PAYOUT_COMPLETED.value
        guarantee_event.payout_completed_at = datetime.utcnow()
        
        db.commit()
        db.refresh(guarantee_event)
        
        event_bus.publish(EventTopics.PAYOUT_COMPLETED, {
            "guarantee_event_id": guarantee_event.id,
            "supplier_id": guarantee_event.supplier_id,
            "payout_amount": guarantee_event.payout_amount
        })
        
        logger.info(f"Payout completed: {guarantee_event_id}")
        return guarantee_event
    
    @staticmethod
    def get_exposure(db: Session, exposure_id: int) -> Optional[Exposure]:
        """Get exposure by ID."""
        return db.query(Exposure).filter(Exposure.id == exposure_id).first()
    
    @staticmethod
    def get_exposure_by_invoice(db: Session, invoice_id: int) -> Optional[Exposure]:
        """Get exposure by invoice ID."""
        return db.query(Exposure).filter(Exposure.invoice_id == invoice_id).first()
    
    @staticmethod
    def get_exposures_by_retailer(db: Session, retailer_id: int) -> List[Exposure]:
        """Get all exposures for a retailer."""
        return db.query(Exposure).filter(Exposure.retailer_id == retailer_id).all()
    
    @staticmethod
    def get_exposure_summary(db: Session, retailer_id: int) -> dict:
        """Get exposure summary for a retailer."""
        exposures = db.query(Exposure).filter(Exposure.retailer_id == retailer_id).all()
        
        total_reserved = sum(e.amount_reserved for e in exposures if e.status == ExposureStatus.RESERVED.value)
        active_count = len([e for e in exposures if e.status == ExposureStatus.RESERVED.value])
        activated_count = len([e for e in exposures if e.status == ExposureStatus.ACTIVATED.value])
        
        return {
            "retailer_id": retailer_id,
            "total_exposures": len(exposures),
            "total_reserved": total_reserved,
            "active_exposures": active_count,
            "activated_count": activated_count
        }
    
    @staticmethod
    def get_guarantee_events(db: Session, status: str = None, skip: int = 0, limit: int = 100) -> List[GuaranteeEvent]:
        """Get guarantee events with optional filter."""
        query = db.query(GuaranteeEvent)
        if status:
            query = query.filter(GuaranteeEvent.status == status)
        return query.order_by(GuaranteeEvent.created_at.desc()).offset(skip).limit(limit).all()
    
    @staticmethod
    def get_guarantee_event(db: Session, guarantee_event_id: int) -> Optional[GuaranteeEvent]:
        """Get guarantee event by ID."""
        return db.query(GuaranteeEvent).filter(GuaranteeEvent.id == guarantee_event_id).first()
    
    @staticmethod
    def get_fee_config(
        db: Session,
        tenant_id: int,
        supplier_id: int = None
    ) -> Dict[str, float]:
        """Get fee configuration for a tenant/supplier.
        
        Priority: supplier-specific > tenant-level > default rates
        """
        if supplier_id:
            config = db.query(SettlementFeeConfig).filter(
                SettlementFeeConfig.tenant_id == tenant_id,
                SettlementFeeConfig.supplier_id == supplier_id,
                SettlementFeeConfig.is_active == 1
            ).first()
            if config:
                return {
                    "platform_fee_pct": config.platform_fee_pct,
                    "processing_fee_pct": config.processing_fee_pct,
                    "gst_pct": config.gst_pct,
                    "min_platform_fee": config.min_platform_fee,
                    "max_platform_fee": config.max_platform_fee
                }
        
        tenant_config = db.query(SettlementFeeConfig).filter(
            SettlementFeeConfig.tenant_id == tenant_id,
            SettlementFeeConfig.supplier_id == None,
            SettlementFeeConfig.is_active == 1
        ).first()
        
        if tenant_config:
            return {
                "platform_fee_pct": tenant_config.platform_fee_pct,
                "processing_fee_pct": tenant_config.processing_fee_pct,
                "gst_pct": tenant_config.gst_pct,
                "min_platform_fee": tenant_config.min_platform_fee,
                "max_platform_fee": tenant_config.max_platform_fee
            }
        
        return {
            "platform_fee_pct": DefaultFeeRates.PLATFORM_FEE_PCT,
            "processing_fee_pct": DefaultFeeRates.PROCESSING_FEE_PCT,
            "gst_pct": DefaultFeeRates.GST_PCT,
            "min_platform_fee": DefaultFeeRates.MIN_PLATFORM_FEE,
            "max_platform_fee": DefaultFeeRates.MAX_PLATFORM_FEE
        }
    
    @staticmethod
    def calculate_fees(
        gross_amount: float,
        fee_config: Dict[str, float]
    ) -> Dict[str, float]:
        """Calculate fees based on gross amount and config.
        
        Returns breakdown of all fees and net payout.
        """
        platform_fee = round(gross_amount * fee_config["platform_fee_pct"] / 100, 2)
        
        if fee_config.get("min_platform_fee") and platform_fee < fee_config["min_platform_fee"]:
            platform_fee = fee_config["min_platform_fee"]
        if fee_config.get("max_platform_fee") and platform_fee > fee_config["max_platform_fee"]:
            platform_fee = fee_config["max_platform_fee"]
        
        processing_fee = round(gross_amount * fee_config["processing_fee_pct"] / 100, 2)
        
        taxable_amount = platform_fee + processing_fee
        gst_amount = round(taxable_amount * fee_config["gst_pct"] / 100, 2)
        
        total_fees = round(platform_fee + processing_fee + gst_amount, 2)
        net_payout = round(gross_amount - total_fees, 2)
        
        return {
            "gross_amount": gross_amount,
            "platform_fee": platform_fee,
            "processing_fee": processing_fee,
            "gst_amount": gst_amount,
            "total_fees": total_fees,
            "net_payout": net_payout,
            "fee_breakdown": {
                "platform_fee_pct": fee_config["platform_fee_pct"],
                "processing_fee_pct": fee_config["processing_fee_pct"],
                "gst_pct": fee_config["gst_pct"]
            }
        }
    
    @staticmethod
    def create_settlement(
        db: Session,
        guarantee_event_id: int,
        tenant_id: int,
        payment_method: str = None,
        created_by: int = None
    ) -> PayoutSettlement:
        """Create a payout settlement with fee calculation.
        
        Args:
            db: Database session
            guarantee_event_id: Guarantee event ID
            tenant_id: Tenant ID (required for isolation)
            payment_method: Payment method (NEFT, IMPS, UPI, etc.)
            created_by: User ID who created the settlement
        """
        if not tenant_id:
            raise ValueError("tenant_id is required for settlement creation")
        
        guarantee_event = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.id == guarantee_event_id,
            GuaranteeEvent.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not guarantee_event:
            raise ValueError("Guarantee event not found or does not belong to this tenant")
        
        if guarantee_event.status != GuaranteeStatus.ACTIVATED.value:
            raise ValueError(f"Cannot create settlement for status: {guarantee_event.status}")
        
        existing = db.query(PayoutSettlement).filter(
            PayoutSettlement.guarantee_event_id == guarantee_event_id,
            PayoutSettlement.tenant_id == tenant_id,
            PayoutSettlement.status.notin_([SettlementStatus.FAILED.value, SettlementStatus.REVERSED.value])
        ).first()
        if existing:
            raise ValueError("Active settlement already exists for this guarantee event")
        
        fee_config = GuaranteeEngine.get_fee_config(db, tenant_id, guarantee_event.supplier_id)
        fees = GuaranteeEngine.calculate_fees(guarantee_event.payout_amount, fee_config)
        
        settlement = PayoutSettlement(
            tenant_id=tenant_id,
            guarantee_event_id=guarantee_event_id,
            invoice_id=guarantee_event.invoice_id,
            supplier_id=guarantee_event.supplier_id,
            gross_amount=fees["gross_amount"],
            platform_fee=fees["platform_fee"],
            processing_fee=fees["processing_fee"],
            gst_amount=fees["gst_amount"],
            total_fees=fees["total_fees"],
            net_payout=fees["net_payout"],
            fee_breakdown=fees["fee_breakdown"],
            payment_method=payment_method,
            status=SettlementStatus.PENDING.value,
            created_by=created_by
        )
        db.add(settlement)
        
        guarantee_event.fee_amount = fees["total_fees"]
        guarantee_event.net_payout = fees["net_payout"]
        
        db.commit()
        db.refresh(settlement)
        
        logger.info(
            f"Settlement created: {settlement.id} for guarantee {guarantee_event_id}, "
            f"gross={fees['gross_amount']}, fees={fees['total_fees']}, net={fees['net_payout']}"
        )
        
        return settlement
    
    @staticmethod
    def initiate_settlement_payout(
        db: Session,
        settlement_id: int,
        tenant_id: int,
        bank_reference: str = None,
        utr_number: str = None
    ) -> PayoutSettlement:
        """Initiate payout for a settlement.
        
        Args:
            db: Database session
            settlement_id: Settlement ID
            tenant_id: Tenant ID
            bank_reference: Bank reference number
            utr_number: UTR number for tracking
        """
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        settlement = db.query(PayoutSettlement).filter(
            PayoutSettlement.id == settlement_id,
            PayoutSettlement.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not settlement:
            raise ValueError("Settlement not found or does not belong to this tenant")
        
        if settlement.status != SettlementStatus.PENDING.value:
            raise ValueError(f"Cannot initiate payout for status: {settlement.status}")
        
        guarantee_event = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.id == settlement.guarantee_event_id,
            GuaranteeEvent.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not guarantee_event:
            raise ValueError("Guarantee event not found or does not belong to this tenant")
        
        settlement.status = SettlementStatus.PROCESSING.value
        settlement.bank_reference = bank_reference
        settlement.utr_number = utr_number
        settlement.initiated_at = datetime.utcnow()
        
        guarantee_event.status = GuaranteeStatus.PAYOUT_INITIATED.value
        guarantee_event.payout_reference = bank_reference or utr_number
        guarantee_event.payout_initiated_at = datetime.utcnow()
        
        db.commit()
        db.refresh(settlement)
        
        event_bus.publish(EventTopics.PAYOUT_INITIATED, {
            "settlement_id": settlement.id,
            "guarantee_event_id": settlement.guarantee_event_id,
            "supplier_id": settlement.supplier_id,
            "gross_amount": settlement.gross_amount,
            "net_payout": settlement.net_payout,
            "tenant_id": tenant_id
        })
        
        logger.info(f"Settlement payout initiated: {settlement_id}, UTR: {utr_number}")
        return settlement
    
    @staticmethod
    def complete_settlement_payout(
        db: Session,
        settlement_id: int,
        tenant_id: int,
        utr_number: str = None
    ) -> PayoutSettlement:
        """Mark settlement payout as completed.
        
        Args:
            db: Database session
            settlement_id: Settlement ID
            tenant_id: Tenant ID
            utr_number: Final UTR number (if not set earlier)
        """
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        settlement = db.query(PayoutSettlement).filter(
            PayoutSettlement.id == settlement_id,
            PayoutSettlement.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not settlement:
            raise ValueError("Settlement not found or does not belong to this tenant")
        
        if settlement.status != SettlementStatus.PROCESSING.value:
            raise ValueError(f"Cannot complete payout for status: {settlement.status}")
        
        guarantee_event = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.id == settlement.guarantee_event_id,
            GuaranteeEvent.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not guarantee_event:
            raise ValueError("Guarantee event not found or does not belong to this tenant")
        
        settlement.status = SettlementStatus.COMPLETED.value
        settlement.completed_at = datetime.utcnow()
        if utr_number:
            settlement.utr_number = utr_number
        
        guarantee_event.status = GuaranteeStatus.PAYOUT_COMPLETED.value
        guarantee_event.payout_completed_at = datetime.utcnow()
        
        db.commit()
        db.refresh(settlement)
        
        event_bus.publish(EventTopics.PAYOUT_COMPLETED, {
            "settlement_id": settlement.id,
            "guarantee_event_id": settlement.guarantee_event_id,
            "supplier_id": settlement.supplier_id,
            "net_payout": settlement.net_payout,
            "utr_number": settlement.utr_number,
            "tenant_id": tenant_id
        })
        
        logger.info(f"Settlement payout completed: {settlement_id}")
        return settlement
    
    @staticmethod
    def fail_settlement_payout(
        db: Session,
        settlement_id: int,
        tenant_id: int,
        failure_reason: str
    ) -> PayoutSettlement:
        """Mark settlement payout as failed.
        
        Args:
            db: Database session
            settlement_id: Settlement ID
            tenant_id: Tenant ID
            failure_reason: Reason for failure
        """
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        settlement = db.query(PayoutSettlement).filter(
            PayoutSettlement.id == settlement_id,
            PayoutSettlement.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not settlement:
            raise ValueError("Settlement not found or does not belong to this tenant")
        
        if settlement.status not in [SettlementStatus.PENDING.value, SettlementStatus.PROCESSING.value]:
            raise ValueError(f"Cannot mark as failed for status: {settlement.status}")
        
        guarantee_event = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.id == settlement.guarantee_event_id,
            GuaranteeEvent.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not guarantee_event:
            raise ValueError("Guarantee event not found or does not belong to this tenant")
        
        settlement.status = SettlementStatus.FAILED.value
        settlement.failed_at = datetime.utcnow()
        settlement.failure_reason = failure_reason
        settlement.retry_count += 1
        
        guarantee_event.status = GuaranteeStatus.PAYOUT_FAILED.value
        guarantee_event.payout_failed_at = datetime.utcnow()
        guarantee_event.failure_reason = failure_reason
        
        db.commit()
        db.refresh(settlement)
        
        logger.warning(f"Settlement payout failed: {settlement_id}, reason: {failure_reason}")
        return settlement
    
    @staticmethod
    def reverse_settlement(
        db: Session,
        settlement_id: int,
        tenant_id: int,
        reason: str,
        reversal_type: str = "full",
        reversal_amount: float = None,
        initiated_by: int = None
    ) -> PayoutReversal:
        """Reverse a completed settlement.
        
        Args:
            db: Database session
            settlement_id: Settlement ID
            tenant_id: Tenant ID
            reason: Reason for reversal
            reversal_type: full or partial
            reversal_amount: Amount to reverse (for partial)
            initiated_by: User ID initiating reversal
        """
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        settlement = db.query(PayoutSettlement).filter(
            PayoutSettlement.id == settlement_id,
            PayoutSettlement.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not settlement:
            raise ValueError("Settlement not found or does not belong to this tenant")
        
        if settlement.status != SettlementStatus.COMPLETED.value:
            raise ValueError(f"Cannot reverse settlement in status: {settlement.status}")
        
        if reversal_type == "full":
            reversal_amount = settlement.net_payout
        elif not reversal_amount or reversal_amount <= 0:
            raise ValueError("reversal_amount required for partial reversal")
        elif reversal_amount > settlement.net_payout:
            raise ValueError("reversal_amount cannot exceed net_payout")
        
        guarantee_event = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.id == settlement.guarantee_event_id,
            GuaranteeEvent.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not guarantee_event:
            raise ValueError("Guarantee event not found or does not belong to this tenant")
        
        reversal = PayoutReversal(
            tenant_id=tenant_id,
            settlement_id=settlement_id,
            guarantee_event_id=settlement.guarantee_event_id,
            original_amount=settlement.net_payout,
            reversal_amount=reversal_amount,
            reason=reason,
            reversal_type=reversal_type,
            status="pending",
            initiated_by=initiated_by
        )
        db.add(reversal)
        
        settlement.status = SettlementStatus.REVERSED.value
        settlement.reversed_at = datetime.utcnow()
        settlement.reversal_reason = reason
        
        guarantee_event.status = GuaranteeStatus.REVERSED.value
        guarantee_event.reversed_at = datetime.utcnow()
        guarantee_event.reversal_reason = reason
        
        exposure = db.query(Exposure).filter(
            Exposure.invoice_id == guarantee_event.invoice_id,
            Exposure.tenant_id == tenant_id
        ).with_for_update().first()
        
        if exposure and reversal_type == "full":
            CreditScoringService.release_utilized_limit(
                db, exposure.retailer_id, exposure.amount_reserved,
                tenant_id=tenant_id, use_lock=True
            )
            exposure.status = ExposureStatus.RELEASED.value
            exposure.released_at = datetime.utcnow()
            
            logger.info(
                f"Credit limit released for retailer {exposure.retailer_id} "
                f"due to full reversal of settlement {settlement_id}"
            )
        
        db.commit()
        db.refresh(reversal)
        
        logger.info(
            f"Settlement reversal initiated: {reversal.id} for settlement {settlement_id}, "
            f"amount={reversal_amount}, type={reversal_type}"
        )
        
        return reversal
    
    @staticmethod
    def complete_reversal(
        db: Session,
        reversal_id: int,
        tenant_id: int,
        bank_reference: str = None,
        approved_by: int = None
    ) -> PayoutReversal:
        """Complete a pending reversal.
        
        Args:
            db: Database session
            reversal_id: Reversal ID
            tenant_id: Tenant ID
            bank_reference: Bank reference for reversal
            approved_by: User ID who approved the reversal
        """
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        reversal = db.query(PayoutReversal).filter(
            PayoutReversal.id == reversal_id,
            PayoutReversal.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not reversal:
            raise ValueError("Reversal not found or does not belong to this tenant")
        
        if reversal.status != "pending":
            raise ValueError(f"Cannot complete reversal in status: {reversal.status}")
        
        settlement = db.query(PayoutSettlement).filter(
            PayoutSettlement.id == reversal.settlement_id,
            PayoutSettlement.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not settlement:
            raise ValueError("Settlement not found or does not belong to this tenant")
        
        guarantee_event = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.id == reversal.guarantee_event_id,
            GuaranteeEvent.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not guarantee_event:
            raise ValueError("Guarantee event not found or does not belong to this tenant")
        
        exposure = db.query(Exposure).filter(
            Exposure.invoice_id == guarantee_event.invoice_id,
            Exposure.tenant_id == tenant_id
        ).with_for_update().first()
        
        reversal.status = "completed"
        reversal.completed_at = datetime.utcnow()
        reversal.bank_reference = bank_reference
        reversal.approved_by = approved_by
        
        settlement.reversal_reference = bank_reference
        
        if exposure and exposure.status != ExposureStatus.RELEASED.value:
            if reversal.reversal_type == "full":
                release_amount = exposure.amount_reserved
            else:
                proportional = reversal.reversal_amount / reversal.original_amount
                release_amount = round(proportional * exposure.amount_reserved, 2)
            
            CreditScoringService.release_utilized_limit(
                db, exposure.retailer_id, release_amount,
                tenant_id=tenant_id, use_lock=True
            )
            
            event_bus.publish(EventTopics.CREDIT_LIMIT_CHANGED, {
                "retailer_id": exposure.retailer_id,
                "tenant_id": tenant_id,
                "reason": "reversal_credit_release",
                "reversal_amount": reversal.reversal_amount,
                "credit_released": release_amount,
                "reversal_id": reversal_id
            })
            
            logger.info(
                f"Credit limit released for retailer {exposure.retailer_id}: "
                f"amount={release_amount} due to reversal completion"
            )
            
            if reversal.reversal_type == "full":
                exposure.status = ExposureStatus.RELEASED.value
                exposure.released_at = datetime.utcnow()
        
        db.commit()
        db.refresh(reversal)
        
        logger.info(f"Reversal completed: {reversal_id}")
        return reversal
    
    @staticmethod
    def record_recovery(
        db: Session,
        guarantee_event_id: int,
        tenant_id: int,
        amount: float,
        recovery_type: str = RecoveryType.RETAILER_PAYMENT.value,
        payment_reference: str = None,
        notes: str = None,
        created_by: int = None
    ) -> RecoveryRecord:
        """Record a recovery for a defaulted guarantee.
        
        Args:
            db: Database session
            guarantee_event_id: Guarantee event ID
            tenant_id: Tenant ID
            amount: Recovery amount
            recovery_type: Type of recovery
            payment_reference: Payment reference
            notes: Additional notes
            created_by: User ID recording the recovery
        """
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        guarantee_event = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.id == guarantee_event_id,
            GuaranteeEvent.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not guarantee_event:
            raise ValueError("Guarantee event not found or does not belong to this tenant")
        
        if guarantee_event.status not in [
            GuaranteeStatus.PAYOUT_COMPLETED.value,
            GuaranteeStatus.PARTIALLY_RECOVERED.value
        ]:
            raise ValueError(f"Cannot record recovery for status: {guarantee_event.status}")
        
        if amount <= 0:
            raise ValueError("Recovery amount must be positive")
        
        total_recoverable = guarantee_event.payout_amount - guarantee_event.recovery_amount
        if amount > total_recoverable:
            raise ValueError(f"Recovery amount cannot exceed remaining recoverable: {total_recoverable}")
        
        exposure = db.query(Exposure).filter(
            Exposure.invoice_id == guarantee_event.invoice_id,
            Exposure.tenant_id == tenant_id
        ).with_for_update().first()
        
        recovery = RecoveryRecord(
            tenant_id=tenant_id,
            guarantee_event_id=guarantee_event_id,
            invoice_id=guarantee_event.invoice_id,
            retailer_id=guarantee_event.retailer_id,
            recovery_type=recovery_type,
            amount=amount,
            payment_reference=payment_reference,
            notes=notes,
            created_by=created_by
        )
        db.add(recovery)
        
        old_recovery_amount = guarantee_event.recovery_amount
        guarantee_event.recovery_amount += amount
        
        is_fully_recovered = guarantee_event.recovery_amount >= guarantee_event.payout_amount
        
        if exposure and exposure.status == ExposureStatus.ACTIVATED.value:
            if is_fully_recovered:
                release_amount = exposure.amount_reserved
            else:
                proportional_release = (amount / guarantee_event.payout_amount) * exposure.amount_reserved
                release_amount = round(proportional_release, 2)
            
            CreditScoringService.release_utilized_limit(
                db, exposure.retailer_id, release_amount,
                tenant_id=tenant_id, use_lock=True
            )
            
            event_bus.publish(EventTopics.CREDIT_LIMIT_CHANGED, {
                "retailer_id": exposure.retailer_id,
                "tenant_id": tenant_id,
                "reason": "recovery_credit_release",
                "recovery_amount": amount,
                "credit_released": release_amount,
                "guarantee_event_id": guarantee_event_id
            })
            
            logger.info(
                f"Credit limit released for retailer {exposure.retailer_id}: "
                f"amount={release_amount} due to recovery of {amount}"
            )
            
            if is_fully_recovered:
                exposure.status = ExposureStatus.RELEASED.value
                exposure.released_at = datetime.utcnow()
        
        if is_fully_recovered:
            guarantee_event.status = GuaranteeStatus.RECOVERED.value
        else:
            guarantee_event.status = GuaranteeStatus.PARTIALLY_RECOVERED.value
        
        db.commit()
        db.refresh(recovery)
        
        logger.info(
            f"Recovery recorded: {recovery.id} for guarantee {guarantee_event_id}, "
            f"amount={amount}, total_recovered={guarantee_event.recovery_amount}, "
            f"fully_recovered={is_fully_recovered}"
        )
        
        return recovery
    
    @staticmethod
    def get_settlement(db: Session, settlement_id: int, tenant_id: int = None) -> Optional[PayoutSettlement]:
        """Get settlement by ID."""
        query = db.query(PayoutSettlement).filter(PayoutSettlement.id == settlement_id)
        if tenant_id:
            query = query.filter(PayoutSettlement.tenant_id == tenant_id)
        return query.first()
    
    @staticmethod
    def get_settlement_by_guarantee(db: Session, guarantee_event_id: int, tenant_id: int = None) -> Optional[PayoutSettlement]:
        """Get settlement by guarantee event ID."""
        query = db.query(PayoutSettlement).filter(
            PayoutSettlement.guarantee_event_id == guarantee_event_id
        )
        if tenant_id:
            query = query.filter(PayoutSettlement.tenant_id == tenant_id)
        return query.order_by(PayoutSettlement.created_at.desc()).first()
    
    @staticmethod
    def get_recoveries(
        db: Session,
        guarantee_event_id: int,
        tenant_id: int = None
    ) -> List[RecoveryRecord]:
        """Get all recovery records for a guarantee event."""
        query = db.query(RecoveryRecord).filter(
            RecoveryRecord.guarantee_event_id == guarantee_event_id
        )
        if tenant_id:
            query = query.filter(RecoveryRecord.tenant_id == tenant_id)
        return query.order_by(RecoveryRecord.created_at.desc()).all()
    
    @staticmethod
    def get_reversals(
        db: Session,
        settlement_id: int = None,
        guarantee_event_id: int = None,
        tenant_id: int = None
    ) -> List[PayoutReversal]:
        """Get reversal records."""
        query = db.query(PayoutReversal)
        if settlement_id:
            query = query.filter(PayoutReversal.settlement_id == settlement_id)
        if guarantee_event_id:
            query = query.filter(PayoutReversal.guarantee_event_id == guarantee_event_id)
        if tenant_id:
            query = query.filter(PayoutReversal.tenant_id == tenant_id)
        return query.order_by(PayoutReversal.initiated_at.desc()).all()
    
    @staticmethod
    def configure_fees(
        db: Session,
        tenant_id: int,
        supplier_id: int = None,
        platform_fee_pct: float = None,
        processing_fee_pct: float = None,
        gst_pct: float = None,
        min_platform_fee: float = None,
        max_platform_fee: float = None
    ) -> SettlementFeeConfig:
        """Configure fee rates for a tenant or supplier.
        
        Args:
            db: Database session
            tenant_id: Tenant ID
            supplier_id: Supplier ID (optional, for supplier-specific rates)
            platform_fee_pct: Platform fee percentage
            processing_fee_pct: Processing fee percentage
            gst_pct: GST percentage
            min_platform_fee: Minimum platform fee
            max_platform_fee: Maximum platform fee cap
        """
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        existing = db.query(SettlementFeeConfig).filter(
            SettlementFeeConfig.tenant_id == tenant_id,
            SettlementFeeConfig.supplier_id == supplier_id,
            SettlementFeeConfig.is_active == 1
        ).first()
        
        if existing:
            if platform_fee_pct is not None:
                existing.platform_fee_pct = platform_fee_pct
            if processing_fee_pct is not None:
                existing.processing_fee_pct = processing_fee_pct
            if gst_pct is not None:
                existing.gst_pct = gst_pct
            if min_platform_fee is not None:
                existing.min_platform_fee = min_platform_fee
            if max_platform_fee is not None:
                existing.max_platform_fee = max_platform_fee
            db.commit()
            db.refresh(existing)
            return existing
        
        config = SettlementFeeConfig(
            tenant_id=tenant_id,
            supplier_id=supplier_id,
            platform_fee_pct=platform_fee_pct or DefaultFeeRates.PLATFORM_FEE_PCT,
            processing_fee_pct=processing_fee_pct or DefaultFeeRates.PROCESSING_FEE_PCT,
            gst_pct=gst_pct or DefaultFeeRates.GST_PCT,
            min_platform_fee=min_platform_fee or DefaultFeeRates.MIN_PLATFORM_FEE,
            max_platform_fee=max_platform_fee
        )
        db.add(config)
        db.commit()
        db.refresh(config)
        
        logger.info(
            f"Fee config created: tenant={tenant_id}, supplier={supplier_id}, "
            f"platform={config.platform_fee_pct}%, processing={config.processing_fee_pct}%"
        )
        
        return config
