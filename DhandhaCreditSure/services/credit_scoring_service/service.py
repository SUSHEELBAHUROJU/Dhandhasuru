from sqlalchemy.orm import Session
from sqlalchemy import func as sql_func
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import random
from core.event_bus import event_bus, EventTopics
from core.logging_config import get_logger
from core.config import settings
from services.kyc_service.models import Retailer, KYCStatus
from .models import CreditLimit, CreditScoreHistory, CreditLimitHistory, DelinquencyRecord
from .schemas import CreditLimitAssign

logger = get_logger(__name__)


class LimitChangeReason:
    INITIAL_ASSIGNMENT = "initial_assignment"
    MANUAL_ADJUSTMENT = "manual_adjustment"
    SCORE_UPDATE = "score_update"
    DELINQUENCY_REDUCTION = "delinquency_reduction"
    DELINQUENCY_RECOVERY = "delinquency_recovery"
    PAYMENT_HISTORY_IMPROVEMENT = "payment_history_improvement"
    UTILIZATION_INCREASE = "utilization_increase"
    BLOCK_APPLIED = "block_applied"
    BLOCK_REMOVED = "block_removed"


class DelinquencyType:
    LATE_PAYMENT = "late_payment"
    OVERDUE_INVOICE = "overdue_invoice"
    DEFAULT = "default"
    PARTIAL_PAYMENT = "partial_payment"


class DelinquencySeverity:
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class CreditScoringService:
    """
    Credit Scoring Service
    
    This is a MOCK implementation that can be replaced with real credit bureau
    integrations (CIBIL, Experian, etc.) and bank statement analysis.
    
    To replace with real providers:
    1. Implement adapters in /adapters/credit_bureau/
    2. Replace the calculate_credit_score method with real API calls
    3. Update score_factors to reflect actual data sources
    """
    
    @staticmethod
    def calculate_credit_score(
        db: Session, 
        retailer_id: int,
        tenant_id: int = None
    ) -> Dict[str, Any]:
        """
        Calculate credit score for a retailer.
        
        MOCK IMPLEMENTATION:
        - Simulates credit bureau check
        - Simulates bank statement analysis
        - Returns score between 300-900
        
        Replace with real integrations for production.
        
        Args:
            db: Database session
            retailer_id: Retailer ID
            tenant_id: Tenant ID for isolation (inherited from retailer if not provided)
        """
        retailer = db.query(Retailer).filter(Retailer.id == retailer_id).first()
        if not retailer:
            raise ValueError("Retailer not found")
        
        effective_tenant_id = tenant_id or retailer.tenant_id
        
        if retailer.kyc_status != KYCStatus.APPROVED.value:
            raise ValueError("KYC must be approved before credit scoring")
        
        base_score = random.randint(500, 750)
        
        factors = {
            "pan_verified": True,
            "gst_verified": retailer.gst is not None,
            "bank_connected": retailer.bank_account_number is not None,
            "business_vintage_months": random.randint(12, 60),
            "monthly_turnover": random.randint(100000, 1000000),
            "existing_loans": random.randint(0, 2),
            "payment_history_score": random.randint(70, 100)
        }
        
        if factors["gst_verified"]:
            base_score += 30
        if factors["bank_connected"]:
            base_score += 20
        if factors["business_vintage_months"] > 24:
            base_score += 25
        if factors["payment_history_score"] > 85:
            base_score += 25
        if factors["existing_loans"] > 1:
            base_score -= 20
        
        score = max(settings.MIN_CREDIT_SCORE, min(settings.MAX_CREDIT_SCORE, base_score))
        
        score_history = CreditScoreHistory(
            tenant_id=effective_tenant_id,
            retailer_id=retailer_id,
            score=score,
            factors=factors,
            data_sources=["mock_credit_bureau", "mock_bank_statement"]
        )
        db.add(score_history)
        db.commit()
        
        if score >= settings.CREDIT_SCORE_THRESHOLD:
            recommendation = "APPROVE"
            recommended_limit = CreditScoringService._calculate_recommended_limit(score, factors)
        else:
            recommendation = "MANUAL_REVIEW"
            recommended_limit = 0
        
        event_bus.publish(EventTopics.CREDIT_SCORED, {
            "retailer_id": retailer_id,
            "score": score,
            "recommendation": recommendation,
            "recommended_limit": recommended_limit
        })
        
        logger.info(f"Credit score calculated for retailer {retailer_id}: {score}")
        
        return {
            "retailer_id": retailer_id,
            "score": score,
            "factors": factors,
            "recommendation": recommendation,
            "recommended_limit": recommended_limit
        }
    
    @staticmethod
    def _calculate_recommended_limit(score: int, factors: Dict[str, Any]) -> float:
        """Calculate recommended credit limit based on score and factors."""
        base_limit = settings.DEFAULT_CREDIT_LIMIT
        
        if score >= 800:
            multiplier = 2.0
        elif score >= 700:
            multiplier = 1.5
        elif score >= 650:
            multiplier = 1.0
        else:
            multiplier = 0.5
        
        if factors.get("monthly_turnover", 0) > 500000:
            multiplier *= 1.2
        
        return round(base_limit * multiplier, 2)
    
    @staticmethod
    def assign_credit_limit(
        db: Session, 
        data: CreditLimitAssign, 
        assigned_by: int = None,
        tenant_id: int = None
    ) -> CreditLimit:
        """Assign or update credit limit for a retailer.
        
        Handles legacy records without tenant_id by backfilling on first access.
        
        Args:
            db: Database session
            data: Credit limit assignment data
            assigned_by: User ID of who assigned the limit
            tenant_id: Tenant ID for isolation (inherited from retailer if not provided)
        """
        retailer = db.query(Retailer).filter(Retailer.id == data.retailer_id).first()
        if not retailer:
            raise ValueError("Retailer not found")
        
        effective_tenant_id = tenant_id or data.tenant_id or retailer.tenant_id
        
        if retailer.kyc_status != KYCStatus.APPROVED.value:
            raise ValueError("KYC must be approved before assigning credit limit")
        
        existing = db.query(CreditLimit).filter(
            CreditLimit.retailer_id == data.retailer_id
        ).first()
        
        if existing:
            if effective_tenant_id and existing.tenant_id and existing.tenant_id != effective_tenant_id:
                raise ValueError("Credit limit does not belong to this tenant")
            
            old_limit = existing.limit_total
            difference = data.limit_total - old_limit
            existing.limit_total = data.limit_total
            existing.limit_available = existing.limit_available + difference
            existing.assigned_by = assigned_by
            if not existing.tenant_id and effective_tenant_id:
                existing.tenant_id = effective_tenant_id
                logger.info(f"Backfilled tenant_id={effective_tenant_id} for credit limit {existing.id}")
            db.commit()
            db.refresh(existing)
            credit_limit = existing
        else:
            latest_score = db.query(CreditScoreHistory).filter(
                CreditScoreHistory.retailer_id == data.retailer_id
            ).order_by(CreditScoreHistory.calculated_at.desc()).first()
            
            credit_limit = CreditLimit(
                tenant_id=effective_tenant_id,
                retailer_id=data.retailer_id,
                limit_total=data.limit_total,
                limit_available=data.limit_total,
                limit_utilized=0.0,
                credit_score=latest_score.score if latest_score else None,
                score_factors=latest_score.factors if latest_score else None,
                assigned_by=assigned_by
            )
            db.add(credit_limit)
            db.commit()
            db.refresh(credit_limit)
        
        event_bus.publish(EventTopics.CREDIT_APPROVED, {
            "retailer_id": data.retailer_id,
            "limit_total": credit_limit.limit_total,
            "limit_available": credit_limit.limit_available,
            "assigned_by": assigned_by,
            "tenant_id": effective_tenant_id
        })
        
        logger.info(f"Credit limit assigned for retailer {data.retailer_id}: {credit_limit.limit_total}")
        return credit_limit
    
    @staticmethod
    def get_credit_limit(db: Session, retailer_id: int) -> Optional[CreditLimit]:
        """Get credit limit for a retailer."""
        return db.query(CreditLimit).filter(CreditLimit.retailer_id == retailer_id).first()
    
    @staticmethod
    def get_credit_limit_by_user(db: Session, user_id: int) -> Optional[CreditLimit]:
        """Get credit limit by user ID (via retailer)."""
        retailer = db.query(Retailer).filter(Retailer.user_id == user_id).first()
        if not retailer:
            return None
        return db.query(CreditLimit).filter(CreditLimit.retailer_id == retailer.id).first()
    
    @staticmethod
    def update_utilized_limit(
        db: Session, 
        retailer_id: int, 
        amount: float,
        tenant_id: int = None,
        use_lock: bool = True
    ) -> CreditLimit:
        """Update utilized limit with pessimistic locking (called by Guarantee Engine).
        
        Uses SELECT FOR UPDATE to prevent race conditions when multiple
        requests try to reserve credit simultaneously.
        Enforces tenant isolation when tenant_id is provided.
        Automatically backfills tenant_id on legacy records without one.
        
        Args:
            db: Database session
            retailer_id: Retailer ID
            amount: Amount to reserve
            tenant_id: Tenant ID for isolation
            use_lock: Whether to use pessimistic locking (default True)
        """
        base_query = db.query(CreditLimit).filter(CreditLimit.retailer_id == retailer_id)
        
        if use_lock:
            credit_limit = base_query.with_for_update().first()
        else:
            credit_limit = base_query.first()
            
        if not credit_limit:
            raise ValueError("Credit limit not found for retailer")
        
        if tenant_id and credit_limit.tenant_id and credit_limit.tenant_id != tenant_id:
            raise ValueError("Credit limit does not belong to this tenant")
        
        if tenant_id and not credit_limit.tenant_id:
            credit_limit.tenant_id = tenant_id
            logger.info(f"Backfilled tenant_id={tenant_id} for credit limit {credit_limit.id}")
        
        new_utilized = credit_limit.limit_utilized + amount
        new_available = credit_limit.limit_total - new_utilized
        
        if new_available < 0:
            raise ValueError(
                f"Insufficient credit available. "
                f"Requested: {amount}, Available: {credit_limit.limit_available}"
            )
        
        credit_limit.limit_utilized = new_utilized
        credit_limit.limit_available = new_available
        
        logger.info(
            f"Credit utilized for retailer {retailer_id}: "
            f"amount={amount}, new_utilized={new_utilized}, new_available={new_available}"
        )
        
        return credit_limit
    
    @staticmethod
    def release_utilized_limit(
        db: Session, 
        retailer_id: int, 
        amount: float,
        tenant_id: int = None,
        use_lock: bool = True
    ) -> CreditLimit:
        """Release utilized limit with pessimistic locking (called when payment received).
        
        Uses SELECT FOR UPDATE to prevent race conditions.
        Enforces tenant isolation when tenant_id is provided.
        Automatically backfills tenant_id on legacy records without one.
        
        Args:
            db: Database session
            retailer_id: Retailer ID
            amount: Amount to release
            tenant_id: Tenant ID for isolation
            use_lock: Whether to use pessimistic locking (default True)
        """
        base_query = db.query(CreditLimit).filter(CreditLimit.retailer_id == retailer_id)
        
        if use_lock:
            credit_limit = base_query.with_for_update().first()
        else:
            credit_limit = base_query.first()
            
        if not credit_limit:
            raise ValueError("Credit limit not found for retailer")
        
        if tenant_id and credit_limit.tenant_id and credit_limit.tenant_id != tenant_id:
            raise ValueError("Credit limit does not belong to this tenant")
        
        if tenant_id and not credit_limit.tenant_id:
            credit_limit.tenant_id = tenant_id
            logger.info(f"Backfilled tenant_id={tenant_id} for credit limit {credit_limit.id}")
        
        old_utilized = credit_limit.limit_utilized
        credit_limit.limit_utilized = max(0, credit_limit.limit_utilized - amount)
        credit_limit.limit_available = credit_limit.limit_total - credit_limit.limit_utilized
        
        logger.info(
            f"Credit released for retailer {retailer_id}: "
            f"amount={amount}, old_utilized={old_utilized}, new_utilized={credit_limit.limit_utilized}"
        )
        
        return credit_limit
    
    @staticmethod
    def get_all_credit_limits(db: Session, skip: int = 0, limit: int = 100) -> List[CreditLimit]:
        """Get all credit limits."""
        return db.query(CreditLimit).offset(skip).limit(limit).all()
    
    @staticmethod
    def get_score_history(db: Session, retailer_id: int) -> List[CreditScoreHistory]:
        """Get credit score history for a retailer."""
        return db.query(CreditScoreHistory).filter(
            CreditScoreHistory.retailer_id == retailer_id
        ).order_by(CreditScoreHistory.calculated_at.desc()).all()
    
    @staticmethod
    def _record_limit_change(
        db: Session,
        credit_limit: CreditLimit,
        old_limit_total: float,
        old_limit_available: float,
        reason: str,
        details: Optional[Dict[str, Any]] = None,
        changed_by: Optional[int] = None
    ) -> CreditLimitHistory:
        """Record a credit limit change in history."""
        history = CreditLimitHistory(
            tenant_id=credit_limit.tenant_id,
            retailer_id=credit_limit.retailer_id,
            credit_limit_id=credit_limit.id,
            old_limit_total=old_limit_total,
            new_limit_total=credit_limit.limit_total,
            old_limit_available=old_limit_available,
            new_limit_available=credit_limit.limit_available,
            change_reason=reason,
            change_details=details,
            changed_by=changed_by
        )
        db.add(history)
        return history
    
    @staticmethod
    def adjust_credit_limit(
        db: Session,
        retailer_id: int,
        new_limit: float,
        reason: str,
        details: Optional[Dict[str, Any]] = None,
        changed_by: Optional[int] = None,
        tenant_id: Optional[int] = None
    ) -> CreditLimit:
        """Dynamically adjust credit limit with history tracking.
        
        Args:
            db: Database session
            retailer_id: Retailer ID
            new_limit: New credit limit amount
            reason: Reason for change (use LimitChangeReason constants)
            details: Additional details about the change
            changed_by: User ID of who made the change
            tenant_id: Tenant ID for isolation
        """
        credit_limit = db.query(CreditLimit).filter(
            CreditLimit.retailer_id == retailer_id
        ).with_for_update().first()
        
        if not credit_limit:
            raise ValueError("Credit limit not found for retailer")
        
        if tenant_id and credit_limit.tenant_id and credit_limit.tenant_id != tenant_id:
            raise ValueError("Credit limit does not belong to this tenant")
        
        old_limit_total = credit_limit.limit_total
        old_limit_available = credit_limit.limit_available
        
        difference = new_limit - old_limit_total
        credit_limit.limit_total = new_limit
        credit_limit.limit_available = max(0, credit_limit.limit_available + difference)
        
        CreditScoringService._record_limit_change(
            db=db,
            credit_limit=credit_limit,
            old_limit_total=old_limit_total,
            old_limit_available=old_limit_available,
            reason=reason,
            details=details,
            changed_by=changed_by
        )
        
        db.commit()
        db.refresh(credit_limit)
        
        event_bus.publish(EventTopics.CREDIT_LIMIT_CHANGED, {
            "retailer_id": retailer_id,
            "tenant_id": credit_limit.tenant_id,
            "old_limit": old_limit_total,
            "new_limit": new_limit,
            "old_available": old_limit_available,
            "new_available": credit_limit.limit_available,
            "reason": reason,
            "changed_by": changed_by
        })
        
        logger.info(
            f"Credit limit adjusted for retailer {retailer_id}: "
            f"{old_limit_total} -> {new_limit} ({reason})"
        )
        
        return credit_limit
    
    @staticmethod
    def record_delinquency(
        db: Session,
        retailer_id: int,
        delinquency_type: str,
        days_overdue: int = 0,
        amount_overdue: float = 0.0,
        invoice_id: Optional[int] = None,
        tenant_id: Optional[int] = None,
        notes: Optional[str] = None
    ) -> DelinquencyRecord:
        """Record a delinquency event for a retailer.
        
        Args:
            db: Database session
            retailer_id: Retailer ID
            delinquency_type: Type of delinquency (use DelinquencyType constants)
            days_overdue: Number of days overdue
            amount_overdue: Amount overdue
            invoice_id: Related invoice ID if applicable
            tenant_id: Tenant ID for isolation
            notes: Additional notes
        """
        if days_overdue <= 7:
            severity = DelinquencySeverity.LOW
        elif days_overdue <= 30:
            severity = DelinquencySeverity.MEDIUM
        elif days_overdue <= 60:
            severity = DelinquencySeverity.HIGH
        else:
            severity = DelinquencySeverity.CRITICAL
        
        record = DelinquencyRecord(
            tenant_id=tenant_id,
            retailer_id=retailer_id,
            invoice_id=invoice_id,
            delinquency_type=delinquency_type,
            days_overdue=days_overdue,
            amount_overdue=amount_overdue,
            severity=severity,
            notes=notes
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        
        logger.info(
            f"Delinquency recorded for retailer {retailer_id}: "
            f"type={delinquency_type}, severity={severity}, days={days_overdue}"
        )
        
        return record
    
    @staticmethod
    def resolve_delinquency(
        db: Session,
        delinquency_id: int,
        tenant_id: int = None
    ) -> DelinquencyRecord:
        """Mark a delinquency record as resolved."""
        record = db.query(DelinquencyRecord).filter(
            DelinquencyRecord.id == delinquency_id
        ).first()
        
        if not record:
            raise ValueError("Delinquency record not found")
        
        if tenant_id and record.tenant_id and record.tenant_id != tenant_id:
            raise ValueError("Delinquency record does not belong to this tenant")
        
        record.is_resolved = True
        record.resolved_at = datetime.utcnow()
        db.commit()
        db.refresh(record)
        
        logger.info(f"Delinquency {delinquency_id} resolved for retailer {record.retailer_id}")
        
        return record
    
    @staticmethod
    def calculate_delinquency_score(
        db: Session,
        retailer_id: int,
        tenant_id: int = None
    ) -> int:
        """Calculate delinquency score for a retailer based on past behavior.
        
        Score ranges from 0 (excellent) to 100 (severe delinquency risk).
        """
        query = db.query(DelinquencyRecord).filter(
            DelinquencyRecord.retailer_id == retailer_id,
            DelinquencyRecord.is_resolved == False
        )
        
        if tenant_id:
            query = query.filter(DelinquencyRecord.tenant_id == tenant_id)
        
        unresolved = query.all()
        
        if not unresolved:
            return 0
        
        score = 0
        for record in unresolved:
            if record.severity == DelinquencySeverity.LOW:
                score += 10
            elif record.severity == DelinquencySeverity.MEDIUM:
                score += 25
            elif record.severity == DelinquencySeverity.HIGH:
                score += 40
            elif record.severity == DelinquencySeverity.CRITICAL:
                score += 60
        
        return min(100, score)
    
    @staticmethod
    def check_and_update_delinquency(
        db: Session,
        retailer_id: int,
        tenant_id: Optional[int] = None,
        auto_adjust_limit: bool = True
    ) -> Dict[str, Any]:
        """Check retailer for delinquency and optionally adjust credit limit.
        
        This method should be called periodically or after payment events.
        Enforces tenant isolation and maintains limit_available >= 0 invariant.
        
        Args:
            db: Database session
            retailer_id: Retailer ID
            tenant_id: Tenant ID for isolation (required for multi-tenant mode)
            auto_adjust_limit: Whether to auto-adjust limit based on delinquency
            
        Returns:
            Dict with delinquency_score, adjustment_made, and current limit info
        """
        credit_limit = db.query(CreditLimit).filter(
            CreditLimit.retailer_id == retailer_id
        ).with_for_update().first()
        
        if not credit_limit:
            raise ValueError("Credit limit not found for retailer")
        
        if tenant_id and credit_limit.tenant_id and credit_limit.tenant_id != tenant_id:
            raise ValueError("Credit limit does not belong to this tenant")
        
        effective_tenant_id = tenant_id or credit_limit.tenant_id
        
        delinquency_score = CreditScoringService.calculate_delinquency_score(
            db, retailer_id, effective_tenant_id
        )
        
        credit_limit.delinquency_score = delinquency_score
        credit_limit.last_delinquency_check = datetime.utcnow()
        
        adjustment_made = False
        old_limit = credit_limit.limit_total
        old_available = credit_limit.limit_available
        new_limit = old_limit
        
        if auto_adjust_limit and delinquency_score > 0:
            if delinquency_score >= 60:
                reduction_pct = 0.50
            elif delinquency_score >= 40:
                reduction_pct = 0.30
            elif delinquency_score >= 25:
                reduction_pct = 0.20
            else:
                reduction_pct = 0.10
            
            new_limit = round(old_limit * (1 - reduction_pct), 2)
            
            min_limit = credit_limit.limit_utilized
            if new_limit < min_limit:
                new_limit = min_limit
                logger.warning(
                    f"Delinquency reduction clamped to utilized amount for retailer {retailer_id}: "
                    f"min_limit={min_limit}"
                )
            
            if new_limit < old_limit:
                credit_limit.limit_total = new_limit
                credit_limit.limit_available = max(0, new_limit - credit_limit.limit_utilized)
                
                CreditScoringService._record_limit_change(
                    db=db,
                    credit_limit=credit_limit,
                    old_limit_total=old_limit,
                    old_limit_available=old_available,
                    reason=LimitChangeReason.DELINQUENCY_REDUCTION,
                    details={
                        "delinquency_score": delinquency_score,
                        "reduction_pct": reduction_pct,
                        "tenant_id": effective_tenant_id
                    }
                )
                
                adjustment_made = True
                
                event_bus.publish(EventTopics.CREDIT_LIMIT_CHANGED, {
                    "retailer_id": retailer_id,
                    "tenant_id": effective_tenant_id,
                    "old_limit": old_limit,
                    "new_limit": new_limit,
                    "old_available": old_available,
                    "new_available": credit_limit.limit_available,
                    "reason": LimitChangeReason.DELINQUENCY_REDUCTION,
                    "delinquency_score": delinquency_score
                })
                
                logger.info(
                    f"Auto-reduced credit limit for retailer {retailer_id}: "
                    f"{old_limit} -> {new_limit} (delinquency_score={delinquency_score})"
                )
        
        db.commit()
        db.refresh(credit_limit)
        
        return {
            "retailer_id": retailer_id,
            "delinquency_score": delinquency_score,
            "adjustment_made": adjustment_made,
            "old_limit": old_limit,
            "new_limit": credit_limit.limit_total,
            "limit_available": credit_limit.limit_available,
            "is_blocked": credit_limit.is_blocked
        }
    
    @staticmethod
    def get_limit_history(
        db: Session,
        retailer_id: int,
        tenant_id: int = None,
        limit: int = 50
    ) -> List[CreditLimitHistory]:
        """Get credit limit change history for a retailer."""
        query = db.query(CreditLimitHistory).filter(
            CreditLimitHistory.retailer_id == retailer_id
        )
        
        if tenant_id:
            query = query.filter(CreditLimitHistory.tenant_id == tenant_id)
        
        return query.order_by(CreditLimitHistory.changed_at.desc()).limit(limit).all()
    
    @staticmethod
    def get_delinquency_records(
        db: Session,
        retailer_id: int,
        include_resolved: bool = False,
        tenant_id: int = None
    ) -> List[DelinquencyRecord]:
        """Get delinquency records for a retailer."""
        query = db.query(DelinquencyRecord).filter(
            DelinquencyRecord.retailer_id == retailer_id
        )
        
        if tenant_id:
            query = query.filter(DelinquencyRecord.tenant_id == tenant_id)
        
        if not include_resolved:
            query = query.filter(DelinquencyRecord.is_resolved == False)
        
        return query.order_by(DelinquencyRecord.created_at.desc()).all()
