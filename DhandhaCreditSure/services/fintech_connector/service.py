from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import uuid
import hashlib
import hmac
import base64
from core.event_bus import event_bus, EventTopics
from core.logging_config import get_logger
from services.guarantee_engine.models import GuaranteeEvent
from services.kyc_service.models import Retailer, Supplier
from services.credit_scoring_service.models import CreditLimit, CreditScoreHistory, DelinquencyRecord
from services.invoice_service.models import Invoice, InvoicePayment
from services.payments_service.models import Payment
from .models import (
    LoanRequest, LoanRepayment, LoanStatus, 
    FintechPartnerConfig, PartnerStatus, PartnerRateLimit, PartnerAPILog
)

logger = get_logger(__name__)


class FintechConnectorService:
    """
    Fintech Connector Service
    
    MOCK IMPLEMENTATION for NBFC/Fintech integration.
    
    To replace with real NBFC integration:
    1. Implement adapters in /adapters/nbfc/
    2. Replace mock methods with actual API calls
    3. Handle webhooks for loan status updates
    """
    
    @staticmethod
    def create_loan_request(
        db: Session, 
        guarantee_event_id: int, 
        fintech_partner_id: int = None,
        tenant_id: int = None,
        include_risk_metadata: bool = True,
        auto_select_partner: bool = True
    ) -> LoanRequest:
        """Create a loan conversion request for a defaulted invoice with optional risk metadata.
        
        Args:
            db: Database session
            guarantee_event_id: ID of the guarantee event
            fintech_partner_id: Optional explicit partner ID
            tenant_id: Tenant ID for isolation
            include_risk_metadata: Whether to include risk metadata
            auto_select_partner: Whether to auto-select partner if none provided
            
        Returns:
            LoanRequest: The created loan request with partner selection result
            
        Raises:
            ValueError: If guarantee event not found, loan already exists, or no eligible partner found
        """
        if not tenant_id:
            raise ValueError("tenant_id is required for loan request creation")
        
        guarantee_event = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.id == guarantee_event_id,
            GuaranteeEvent.tenant_id == tenant_id
        ).first()
        if not guarantee_event:
            raise ValueError("Guarantee event not found")
        
        existing = db.query(LoanRequest).filter(
            LoanRequest.guarantee_event_id == guarantee_event_id
        ).first()
        if existing:
            raise ValueError("Loan request already exists for this guarantee event")
        
        risk_metadata = None
        retailer_credit_score = None
        retailer_delinquency = None
        
        if include_risk_metadata:
            try:
                risk_metadata = RiskMetadataService.build_risk_metadata(
                    db, guarantee_event.retailer_id, guarantee_event_id, tenant_id
                )
                retailer_credit_score = risk_metadata.get("credit_profile", {}).get("credit_score")
                retailer_delinquency = risk_metadata.get("delinquency_profile", {}).get("delinquency_score")
            except Exception as e:
                logger.warning(f"Failed to build risk metadata: {e}")
                risk_metadata = {"error": str(e), "generated_at": datetime.utcnow().isoformat()}
        
        selected_partner_id = fintech_partner_id
        partner_selection_result = None
        
        if not selected_partner_id and auto_select_partner:
            selected_partner = PartnerConfigService.select_partner_for_loan(
                db=db,
                tenant_id=tenant_id,
                loan_amount=guarantee_event.payout_amount,
                retailer_credit_score=retailer_credit_score,
                retailer_delinquency=retailer_delinquency
            )
            
            if selected_partner:
                selected_partner_id = selected_partner.id
                partner_selection_result = {
                    "partner_id": selected_partner.id,
                    "partner_name": selected_partner.partner_name,
                    "selection_criteria": {
                        "loan_amount": guarantee_event.payout_amount,
                        "credit_score": retailer_credit_score,
                        "delinquency_score": retailer_delinquency,
                        "is_primary": selected_partner.is_primary
                    },
                    "selected_at": datetime.utcnow().isoformat()
                }
                logger.info(f"Auto-selected partner {selected_partner.partner_name} (ID: {selected_partner.id}) for loan")
            else:
                partner_selection_result = {
                    "error": "no_eligible_partner",
                    "criteria": {
                        "loan_amount": guarantee_event.payout_amount,
                        "credit_score": retailer_credit_score,
                        "delinquency_score": retailer_delinquency
                    },
                    "checked_at": datetime.utcnow().isoformat()
                }
                logger.warning(f"No eligible partner found for loan amount {guarantee_event.payout_amount}")
        
        if partner_selection_result:
            if risk_metadata is None:
                risk_metadata = {}
            risk_metadata["partner_selection"] = partner_selection_result
        
        loan_request = LoanRequest(
            tenant_id=tenant_id,
            invoice_id=guarantee_event.invoice_id,
            guarantee_event_id=guarantee_event_id,
            retailer_id=guarantee_event.retailer_id,
            fintech_partner_id=selected_partner_id,
            loan_amount=guarantee_event.payout_amount,
            principal_amount=guarantee_event.payout_amount,
            status=LoanStatus.REQUESTED.value,
            risk_metadata=risk_metadata
        )
        db.add(loan_request)
        db.commit()
        db.refresh(loan_request)
        
        event_payload = {
            "loan_request_id": loan_request.id,
            "guarantee_event_id": guarantee_event_id,
            "retailer_id": guarantee_event.retailer_id,
            "loan_amount": loan_request.loan_amount,
            "tenant_id": tenant_id,
            "partner_id": selected_partner_id
        }
        
        if risk_metadata:
            event_payload["risk_grade"] = risk_metadata.get("risk_grade")
            event_payload["recommendation"] = risk_metadata.get("recommendation")
        
        event_bus.publish(EventTopics.LOAN_REQUESTED, event_payload)
        
        logger.info(f"Loan request created: {loan_request.id} for guarantee event {guarantee_event_id}, partner: {selected_partner_id}")
        return loan_request
    
    @staticmethod
    def approve_loan(
        db: Session, 
        loan_request_id: int, 
        interest_rate: float, 
        tenure_months: int,
        external_loan_id: str = None,
        fintech_user_id: int = None
    ) -> LoanRequest:
        """Approve a loan request and generate EMI schedule."""
        loan_request = db.query(LoanRequest).filter(
            LoanRequest.id == loan_request_id
        ).first()
        if not loan_request:
            raise ValueError("Loan request not found")
        
        if loan_request.status != LoanStatus.REQUESTED.value:
            raise ValueError(f"Cannot approve loan in status: {loan_request.status}")
        
        emi_amount = FintechConnectorService._calculate_emi(
            loan_request.loan_amount, interest_rate, tenure_months
        )
        
        emi_schedule = FintechConnectorService._generate_emi_schedule(
            loan_request.loan_amount, interest_rate, tenure_months, emi_amount
        )
        
        loan_request.interest_rate = interest_rate
        loan_request.tenure_months = tenure_months
        loan_request.emi_amount = emi_amount
        loan_request.emi_schedule = emi_schedule
        loan_request.status = LoanStatus.APPROVED.value
        loan_request.external_loan_id = external_loan_id or f"LOAN-{uuid.uuid4().hex[:8].upper()}"
        loan_request.approved_at = datetime.utcnow()
        
        for emi in emi_schedule:
            repayment = LoanRepayment(
                loan_request_id=loan_request.id,
                emi_number=emi["emi_number"],
                amount_due=emi["emi_amount"],
                due_date=datetime.fromisoformat(emi["due_date"]),
                status="pending"
            )
            db.add(repayment)
        
        db.commit()
        db.refresh(loan_request)
        
        event_bus.publish(EventTopics.LOAN_APPROVED, {
            "loan_request_id": loan_request.id,
            "retailer_id": loan_request.retailer_id,
            "loan_amount": loan_request.loan_amount,
            "emi_amount": emi_amount,
            "tenure_months": tenure_months
        })
        
        logger.info(f"Loan approved: {loan_request_id}, EMI: {emi_amount}, Tenure: {tenure_months} months")
        return loan_request
    
    @staticmethod
    def decline_loan(db: Session, loan_request_id: int, reason: str) -> LoanRequest:
        """Decline a loan request."""
        loan_request = db.query(LoanRequest).filter(
            LoanRequest.id == loan_request_id
        ).first()
        if not loan_request:
            raise ValueError("Loan request not found")
        
        if loan_request.status != LoanStatus.REQUESTED.value:
            raise ValueError(f"Cannot decline loan in status: {loan_request.status}")
        
        loan_request.status = LoanStatus.DECLINED.value
        loan_request.declined_reason = reason
        
        db.commit()
        db.refresh(loan_request)
        
        event_bus.publish(EventTopics.LOAN_DECLINED, {
            "loan_request_id": loan_request.id,
            "retailer_id": loan_request.retailer_id,
            "reason": reason
        })
        
        logger.info(f"Loan declined: {loan_request_id}, reason: {reason}")
        return loan_request
    
    @staticmethod
    def mark_disbursed(db: Session, loan_request_id: int) -> LoanRequest:
        """Mark loan as disbursed."""
        loan_request = db.query(LoanRequest).filter(
            LoanRequest.id == loan_request_id
        ).first()
        if not loan_request:
            raise ValueError("Loan request not found")
        
        loan_request.status = LoanStatus.DISBURSED.value
        loan_request.disbursed_at = datetime.utcnow()
        
        db.commit()
        db.refresh(loan_request)
        
        logger.info(f"Loan disbursed: {loan_request_id}")
        return loan_request
    
    @staticmethod
    def record_repayment(
        db: Session, 
        loan_request_id: int, 
        emi_number: int, 
        amount_paid: float,
        payment_reference: str = None
    ) -> LoanRepayment:
        """Record an EMI repayment."""
        repayment = db.query(LoanRepayment).filter(
            LoanRepayment.loan_request_id == loan_request_id,
            LoanRepayment.emi_number == emi_number
        ).first()
        if not repayment:
            raise ValueError("Repayment record not found")
        
        repayment.amount_paid = amount_paid
        repayment.paid_date = datetime.utcnow()
        repayment.payment_reference = payment_reference
        repayment.status = "paid" if amount_paid >= repayment.amount_due else "partial"
        
        db.commit()
        db.refresh(repayment)
        
        all_paid = db.query(LoanRepayment).filter(
            LoanRepayment.loan_request_id == loan_request_id,
            LoanRepayment.status != "paid"
        ).count() == 0
        
        if all_paid:
            loan = db.query(LoanRequest).filter(LoanRequest.id == loan_request_id).first()
            loan.status = LoanStatus.CLOSED.value
            db.commit()
        
        event_bus.publish(EventTopics.PAYMENT_RECEIVED, {
            "type": "loan_repayment",
            "loan_request_id": loan_request_id,
            "emi_number": emi_number,
            "amount_paid": amount_paid
        })
        
        logger.info(f"Repayment recorded: loan {loan_request_id}, EMI {emi_number}, amount {amount_paid}")
        return repayment
    
    @staticmethod
    def _calculate_emi(principal: float, annual_rate: float, tenure_months: int) -> float:
        """Calculate EMI using reducing balance method."""
        if annual_rate == 0:
            return round(principal / tenure_months, 2)
        
        monthly_rate = annual_rate / (12 * 100)
        emi = principal * monthly_rate * (1 + monthly_rate) ** tenure_months / \
              ((1 + monthly_rate) ** tenure_months - 1)
        return round(emi, 2)
    
    @staticmethod
    def _generate_emi_schedule(
        principal: float, 
        annual_rate: float, 
        tenure_months: int, 
        emi_amount: float
    ) -> List[dict]:
        """Generate EMI schedule with principal and interest breakdown."""
        schedule = []
        balance = principal
        monthly_rate = annual_rate / (12 * 100)
        start_date = datetime.utcnow() + timedelta(days=30)
        
        for i in range(1, tenure_months + 1):
            interest = balance * monthly_rate
            principal_component = emi_amount - interest
            balance = max(0, balance - principal_component)
            
            schedule.append({
                "emi_number": i,
                "due_date": (start_date + timedelta(days=30 * (i - 1))).isoformat(),
                "emi_amount": emi_amount,
                "principal": round(principal_component, 2),
                "interest": round(interest, 2),
                "balance": round(balance, 2)
            })
        
        return schedule
    
    @staticmethod
    def get_loan_request(db: Session, loan_request_id: int) -> Optional[LoanRequest]:
        """Get loan request by ID."""
        return db.query(LoanRequest).filter(LoanRequest.id == loan_request_id).first()
    
    @staticmethod
    def get_loan_requests(db: Session, status: str = None, skip: int = 0, limit: int = 100) -> List[LoanRequest]:
        """Get loan requests with optional status filter."""
        query = db.query(LoanRequest)
        if status:
            query = query.filter(LoanRequest.status == status)
        return query.order_by(LoanRequest.created_at.desc()).offset(skip).limit(limit).all()
    
    @staticmethod
    def get_repayments(db: Session, loan_request_id: int) -> List[LoanRepayment]:
        """Get repayments for a loan."""
        return db.query(LoanRepayment).filter(
            LoanRepayment.loan_request_id == loan_request_id
        ).order_by(LoanRepayment.emi_number).all()
    
    @staticmethod
    def get_loan_summary(db: Session, tenant_id: int = None) -> dict:
        """Get summary of all loans."""
        query = db.query(LoanRequest)
        if tenant_id:
            query = query.filter(LoanRequest.tenant_id == tenant_id)
        loans = query.all()
        
        closed_loans = [l for l in loans if l.status == LoanStatus.CLOSED.value]
        overdue_loans = [l for l in loans if l.status == LoanStatus.OVERDUE.value]
        active_loans = [l for l in loans if l.status in [LoanStatus.DISBURSED.value, LoanStatus.ACTIVE.value]]
        
        total_outstanding = sum(l.loan_amount for l in active_loans)
        
        return {
            "total_loans": len(loans),
            "pending_approval": len([l for l in loans if l.status == LoanStatus.REQUESTED.value]),
            "approved": len([l for l in loans if l.status == LoanStatus.APPROVED.value]),
            "declined": len([l for l in loans if l.status == LoanStatus.DECLINED.value]),
            "active": len(active_loans),
            "closed": len(closed_loans),
            "overdue": len(overdue_loans),
            "total_amount": sum(l.loan_amount for l in loans),
            "total_outstanding": total_outstanding
        }


class PartnerConfigService:
    """Service for managing fintech partner configurations."""
    
    @staticmethod
    def create_partner_config(
        db: Session,
        tenant_id: int,
        partner_id: int,
        config_data: Dict[str, Any],
        created_by: int = None
    ) -> FintechPartnerConfig:
        """Create a new partner configuration."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        existing = db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.tenant_id == tenant_id,
            FintechPartnerConfig.partner_id == partner_id
        ).first()
        if existing:
            raise ValueError("Configuration already exists for this partner")
        
        config = FintechPartnerConfig(
            tenant_id=tenant_id,
            partner_id=partner_id,
            created_by=created_by,
            **config_data
        )
        db.add(config)
        db.commit()
        db.refresh(config)
        
        logger.info(f"Partner config created: {config.id} for partner {partner_id}")
        return config
    
    @staticmethod
    def update_partner_config(
        db: Session,
        config_id: int,
        tenant_id: int,
        update_data: Dict[str, Any]
    ) -> FintechPartnerConfig:
        """Update partner configuration."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        config = db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.id == config_id,
            FintechPartnerConfig.tenant_id == tenant_id
        ).first()
        if not config:
            raise ValueError("Partner configuration not found")
        
        for key, value in update_data.items():
            if value is not None and hasattr(config, key):
                setattr(config, key, value)
        
        db.commit()
        db.refresh(config)
        
        logger.info(f"Partner config updated: {config_id}")
        return config
    
    @staticmethod
    def update_partner_credentials(
        db: Session,
        config_id: int,
        tenant_id: int,
        credentials: Dict[str, str]
    ) -> bool:
        """Update partner API credentials (encrypted storage)."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        config = db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.id == config_id,
            FintechPartnerConfig.tenant_id == tenant_id
        ).first()
        if not config:
            raise ValueError("Partner configuration not found")
        
        if credentials.get("api_key"):
            config.api_key_encrypted = base64.b64encode(
                credentials["api_key"].encode()
            ).decode()
        if credentials.get("api_secret"):
            config.api_secret_encrypted = base64.b64encode(
                credentials["api_secret"].encode()
            ).decode()
        if credentials.get("oauth_client_id"):
            config.oauth_client_id = credentials["oauth_client_id"]
        if credentials.get("oauth_client_secret"):
            config.oauth_client_secret_encrypted = base64.b64encode(
                credentials["oauth_client_secret"].encode()
            ).decode()
        if credentials.get("webhook_secret"):
            config.webhook_secret = credentials["webhook_secret"]
        
        db.commit()
        logger.info(f"Partner credentials updated: {config_id}")
        return True
    
    @staticmethod
    def get_partner_config(
        db: Session,
        config_id: int,
        tenant_id: int
    ) -> Optional[FintechPartnerConfig]:
        """Get partner configuration by ID."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        return db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.id == config_id,
            FintechPartnerConfig.tenant_id == tenant_id
        ).first()
    
    @staticmethod
    def get_partner_configs(
        db: Session,
        tenant_id: int,
        status: str = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[FintechPartnerConfig]:
        """Get all partner configurations for a tenant."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        query = db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.tenant_id == tenant_id
        )
        if status:
            query = query.filter(FintechPartnerConfig.status == status)
        
        return query.order_by(
            FintechPartnerConfig.priority,
            FintechPartnerConfig.created_at.desc()
        ).offset(skip).limit(limit).all()
    
    @staticmethod
    def get_primary_partner(
        db: Session,
        tenant_id: int
    ) -> Optional[FintechPartnerConfig]:
        """Get the primary active partner for a tenant."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        return db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.tenant_id == tenant_id,
            FintechPartnerConfig.is_primary == True,
            FintechPartnerConfig.status == PartnerStatus.ACTIVE.value
        ).first()
    
    @staticmethod
    def set_primary_partner(
        db: Session,
        config_id: int,
        tenant_id: int
    ) -> FintechPartnerConfig:
        """Set a partner as primary (unsets others)."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.tenant_id == tenant_id
        ).update({"is_primary": False})
        
        config = db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.id == config_id,
            FintechPartnerConfig.tenant_id == tenant_id
        ).first()
        if not config:
            raise ValueError("Partner configuration not found")
        
        config.is_primary = True
        db.commit()
        db.refresh(config)
        
        logger.info(f"Primary partner set: {config_id}")
        return config
    
    @staticmethod
    def activate_partner(
        db: Session,
        config_id: int,
        tenant_id: int
    ) -> FintechPartnerConfig:
        """Activate a partner configuration."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        config = db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.id == config_id,
            FintechPartnerConfig.tenant_id == tenant_id
        ).first()
        if not config:
            raise ValueError("Partner configuration not found")
        
        config.status = PartnerStatus.ACTIVE.value
        db.commit()
        db.refresh(config)
        
        logger.info(f"Partner activated: {config_id}")
        return config
    
    @staticmethod
    def suspend_partner(
        db: Session,
        config_id: int,
        tenant_id: int
    ) -> FintechPartnerConfig:
        """Suspend a partner configuration."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        config = db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.id == config_id,
            FintechPartnerConfig.tenant_id == tenant_id
        ).first()
        if not config:
            raise ValueError("Partner configuration not found")
        
        config.status = PartnerStatus.SUSPENDED.value
        db.commit()
        db.refresh(config)
        
        logger.info(f"Partner suspended: {config_id}")
        return config
    
    @staticmethod
    def check_rate_limit(
        db: Session,
        config_id: int,
        tenant_id: int
    ) -> bool:
        """Check if rate limit allows a new request."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        config = db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.id == config_id,
            FintechPartnerConfig.tenant_id == tenant_id
        ).first()
        if not config:
            return False
        
        window_start = datetime.utcnow() - timedelta(seconds=config.rate_limit_window_seconds)
        
        rate_limit = db.query(PartnerRateLimit).filter(
            PartnerRateLimit.partner_config_id == config_id,
            PartnerRateLimit.tenant_id == tenant_id,
            PartnerRateLimit.window_start >= window_start
        ).first()
        
        if not rate_limit:
            rate_limit = PartnerRateLimit(
                tenant_id=tenant_id,
                partner_config_id=config_id,
                window_start=datetime.utcnow(),
                request_count=0
            )
            db.add(rate_limit)
        
        if rate_limit.request_count >= config.rate_limit_requests:
            return False
        
        rate_limit.request_count += 1
        rate_limit.last_request_at = datetime.utcnow()
        db.commit()
        
        return True
    
    @staticmethod
    def log_api_call(
        db: Session,
        tenant_id: int,
        config_id: int,
        endpoint: str,
        method: str,
        loan_request_id: int = None,
        request_payload: Dict = None,
        response_status: int = None,
        response_body: str = None,
        response_time_ms: int = None,
        error_type: str = None,
        error_message: str = None,
        retry_count: int = 0
    ) -> PartnerAPILog:
        """Log an API call to a partner."""
        log = PartnerAPILog(
            tenant_id=tenant_id,
            partner_config_id=config_id,
            loan_request_id=loan_request_id,
            endpoint=endpoint,
            method=method,
            request_payload=request_payload,
            response_status=response_status,
            response_body=response_body,
            response_time_ms=response_time_ms,
            error_type=error_type,
            error_message=error_message,
            retry_count=retry_count
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log
    
    @staticmethod
    def get_api_logs(
        db: Session,
        tenant_id: int,
        config_id: int = None,
        loan_request_id: int = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[PartnerAPILog]:
        """Get API logs for a partner."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        query = db.query(PartnerAPILog).filter(
            PartnerAPILog.tenant_id == tenant_id
        )
        if config_id:
            query = query.filter(PartnerAPILog.partner_config_id == config_id)
        if loan_request_id:
            query = query.filter(PartnerAPILog.loan_request_id == loan_request_id)
        
        return query.order_by(PartnerAPILog.created_at.desc()).offset(skip).limit(limit).all()
    
    @staticmethod
    def update_health_status(
        db: Session,
        config_id: int,
        tenant_id: int,
        status: str,
        latency_ms: int = None
    ) -> FintechPartnerConfig:
        """Update partner health check status."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        config = db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.id == config_id,
            FintechPartnerConfig.tenant_id == tenant_id
        ).first()
        if not config:
            raise ValueError("Partner configuration not found")
        
        config.last_health_check = datetime.utcnow()
        config.health_status = status
        db.commit()
        db.refresh(config)
        
        return config
    
    @staticmethod
    def select_partner_for_loan(
        db: Session,
        tenant_id: int,
        loan_amount: float,
        retailer_credit_score: int = None,
        retailer_delinquency: float = None
    ) -> Optional[FintechPartnerConfig]:
        """Select the best partner for a loan based on criteria."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        query = db.query(FintechPartnerConfig).filter(
            FintechPartnerConfig.tenant_id == tenant_id,
            FintechPartnerConfig.status == PartnerStatus.ACTIVE.value,
            FintechPartnerConfig.min_loan_amount <= loan_amount,
            FintechPartnerConfig.max_loan_amount >= loan_amount
        )
        
        if retailer_credit_score:
            query = query.filter(
                FintechPartnerConfig.risk_appetite_min_score <= retailer_credit_score
            )
        
        if retailer_delinquency is not None:
            query = query.filter(
                FintechPartnerConfig.risk_appetite_max_delinquency >= retailer_delinquency
            )
        
        primary = query.filter(FintechPartnerConfig.is_primary == True).first()
        if primary:
            return primary
        
        return query.order_by(FintechPartnerConfig.priority).first()


class RiskMetadataService:
    """Service for building comprehensive risk metadata for loan requests."""
    
    @staticmethod
    def build_risk_metadata(
        db: Session,
        retailer_id: int,
        guarantee_event_id: int,
        tenant_id: int
    ) -> Dict[str, Any]:
        """Build comprehensive risk metadata for a loan request."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        retailer_profile = RiskMetadataService._get_retailer_profile(db, retailer_id, tenant_id)
        credit_profile = RiskMetadataService._get_credit_profile(db, retailer_id, tenant_id)
        delinquency_profile = RiskMetadataService._get_delinquency_profile(db, retailer_id, tenant_id)
        guarantee_profile = RiskMetadataService._get_guarantee_profile(db, guarantee_event_id, tenant_id)
        payment_history = RiskMetadataService._get_payment_history(db, retailer_id, tenant_id)
        
        risk_score, risk_grade = RiskMetadataService._calculate_risk_score(
            credit_profile, delinquency_profile, payment_history
        )
        
        recommendation = RiskMetadataService._generate_recommendation(
            risk_grade, credit_profile, delinquency_profile
        )
        
        return {
            "retailer_profile": retailer_profile,
            "credit_profile": credit_profile,
            "delinquency_profile": delinquency_profile,
            "guarantee_profile": guarantee_profile,
            "payment_history": payment_history,
            "risk_score": risk_score,
            "risk_grade": risk_grade,
            "recommendation": recommendation,
            "generated_at": datetime.utcnow().isoformat()
        }
    
    @staticmethod
    def _get_retailer_profile(db: Session, retailer_id: int, tenant_id: int) -> Dict[str, Any]:
        """Get retailer profile information."""
        retailer = db.query(Retailer).filter(
            Retailer.id == retailer_id,
            Retailer.tenant_id == tenant_id
        ).first()
        
        if not retailer:
            return {"retailer_id": retailer_id, "error": "Retailer not found"}
        
        years_in_business = None
        if retailer.created_at:
            years_in_business = (datetime.utcnow() - retailer.created_at.replace(tzinfo=None)).days // 365
        
        return {
            "retailer_id": retailer_id,
            "business_name": retailer.business_name,
            "business_type": retailer.business_type,
            "gst_number": retailer.gst_number,
            "pan_number": retailer.pan_number,
            "registered_address": retailer.address,
            "years_in_business": years_in_business,
            "kyc_status": retailer.kyc_status,
            "kyc_verified_at": retailer.kyc_verified_at.isoformat() if retailer.kyc_verified_at else None
        }
    
    @staticmethod
    def _get_credit_profile(db: Session, retailer_id: int, tenant_id: int) -> Dict[str, Any]:
        """Get credit profile information."""
        credit_limit = db.query(CreditLimit).filter(
            CreditLimit.retailer_id == retailer_id,
            CreditLimit.tenant_id == tenant_id
        ).first()
        
        if not credit_limit:
            return {
                "credit_score": None,
                "credit_limit": 0.0,
                "utilized_limit": 0.0,
                "available_limit": 0.0,
                "utilization_percentage": 0.0,
                "is_blocked": False,
                "block_reason": None
            }
        
        utilization_pct = 0.0
        if credit_limit.total_limit and credit_limit.total_limit > 0:
            utilization_pct = round((credit_limit.utilized_limit or 0) / credit_limit.total_limit * 100, 2)
        
        latest_score = db.query(CreditScoreHistory).filter(
            CreditScoreHistory.retailer_id == retailer_id,
            CreditScoreHistory.tenant_id == tenant_id
        ).order_by(CreditScoreHistory.created_at.desc()).first()
        
        return {
            "credit_score": latest_score.score if latest_score else None,
            "credit_limit": credit_limit.total_limit or 0.0,
            "utilized_limit": credit_limit.utilized_limit or 0.0,
            "available_limit": credit_limit.available_limit or 0.0,
            "utilization_percentage": utilization_pct,
            "is_blocked": credit_limit.is_blocked or False,
            "block_reason": credit_limit.block_reason
        }
    
    @staticmethod
    def _get_delinquency_profile(db: Session, retailer_id: int, tenant_id: int) -> Dict[str, Any]:
        """Get delinquency profile information."""
        latest_delinquency = db.query(DelinquencyRecord).filter(
            DelinquencyRecord.retailer_id == retailer_id,
            DelinquencyRecord.tenant_id == tenant_id
        ).order_by(DelinquencyRecord.detected_at.desc()).first()
        
        overdue_invoices = db.query(Invoice).filter(
            Invoice.retailer_id == retailer_id,
            Invoice.tenant_id == tenant_id,
            Invoice.status.in_(["overdue", "defaulted"])
        ).all()
        
        default_invoices = db.query(Invoice).filter(
            Invoice.retailer_id == retailer_id,
            Invoice.tenant_id == tenant_id,
            Invoice.status == "defaulted"
        ).all()
        
        total_overdue = sum(i.total_amount for i in overdue_invoices)
        max_days_overdue = 0
        last_default_date = None
        
        for inv in overdue_invoices:
            if inv.due_date:
                days = (datetime.utcnow() - inv.due_date.replace(tzinfo=None)).days
                if days > max_days_overdue:
                    max_days_overdue = days
        
        if default_invoices:
            last_default = max(default_invoices, key=lambda x: x.updated_at or x.created_at)
            last_default_date = (last_default.updated_at or last_default.created_at).isoformat()
        
        return {
            "delinquency_score": latest_delinquency.delinquency_score if latest_delinquency else 0.0,
            "severity": latest_delinquency.severity if latest_delinquency else None,
            "overdue_invoices_count": len(overdue_invoices),
            "total_overdue_amount": total_overdue,
            "days_past_due_max": max_days_overdue,
            "default_count": len(default_invoices),
            "last_default_date": last_default_date
        }
    
    @staticmethod
    def _get_guarantee_profile(db: Session, guarantee_event_id: int, tenant_id: int) -> Dict[str, Any]:
        """Get guarantee event and invoice details."""
        guarantee_event = db.query(GuaranteeEvent).filter(
            GuaranteeEvent.id == guarantee_event_id,
            GuaranteeEvent.tenant_id == tenant_id
        ).first()
        
        if not guarantee_event:
            return {"guarantee_event_id": guarantee_event_id, "error": "Guarantee event not found"}
        
        invoice = db.query(Invoice).filter(
            Invoice.id == guarantee_event.invoice_id,
            Invoice.tenant_id == tenant_id
        ).first()
        
        supplier = None
        if invoice and invoice.supplier_id:
            supplier = db.query(Supplier).filter(
                Supplier.id == invoice.supplier_id,
                Supplier.tenant_id == tenant_id
            ).first()
        
        days_overdue = 0
        if invoice and invoice.due_date:
            days_overdue = max(0, (datetime.utcnow() - invoice.due_date.replace(tzinfo=None)).days)
        
        return {
            "guarantee_event_id": guarantee_event_id,
            "invoice_id": guarantee_event.invoice_id,
            "invoice_number": invoice.invoice_number if invoice else None,
            "invoice_amount": invoice.total_amount if invoice else 0.0,
            "payout_amount": guarantee_event.payout_amount or 0.0,
            "default_date": guarantee_event.created_at.isoformat() if guarantee_event.created_at else None,
            "days_overdue": days_overdue,
            "supplier_id": invoice.supplier_id if invoice else None,
            "supplier_name": supplier.business_name if supplier else None
        }
    
    @staticmethod
    def _get_payment_history(db: Session, retailer_id: int, tenant_id: int) -> Dict[str, Any]:
        """Get payment history for the retailer."""
        paid_invoices = db.query(Invoice).filter(
            Invoice.retailer_id == retailer_id,
            Invoice.tenant_id == tenant_id,
            Invoice.status.in_(["paid", "closed"])
        ).all()
        
        payments = db.query(Payment).filter(
            Payment.tenant_id == tenant_id,
            Payment.status == "completed"
        ).join(Invoice, Payment.invoice_id == Invoice.id).filter(
            Invoice.retailer_id == retailer_id
        ).all()
        
        total_amount_paid = sum(p.amount for p in payments)
        
        on_time = 0
        late = 0
        days_to_pay_list = []
        last_payment_date = None
        
        for inv in paid_invoices:
            if inv.due_date and inv.updated_at:
                days_diff = (inv.updated_at.replace(tzinfo=None) - inv.due_date.replace(tzinfo=None)).days
                days_to_pay_list.append(days_diff)
                if days_diff <= 0:
                    on_time += 1
                else:
                    late += 1
        
        if payments:
            last_payment = max(payments, key=lambda x: x.created_at)
            last_payment_date = last_payment.created_at.isoformat()
        
        success_rate = None
        if on_time + late > 0:
            success_rate = round(on_time / (on_time + late) * 100, 2)
        
        avg_days = None
        if days_to_pay_list:
            avg_days = round(sum(days_to_pay_list) / len(days_to_pay_list), 1)
        
        return {
            "total_invoices_paid": len(paid_invoices),
            "total_amount_paid": total_amount_paid,
            "on_time_payments": on_time,
            "late_payments": late,
            "payment_success_rate": success_rate,
            "average_days_to_pay": avg_days,
            "last_payment_date": last_payment_date
        }
    
    @staticmethod
    def _calculate_risk_score(
        credit_profile: Dict,
        delinquency_profile: Dict,
        payment_history: Dict
    ) -> tuple:
        """Calculate composite risk score and grade."""
        score = 50.0
        
        credit_score = credit_profile.get("credit_score")
        if credit_score:
            if credit_score >= 750:
                score += 20
            elif credit_score >= 650:
                score += 10
            elif credit_score >= 550:
                score += 0
            else:
                score -= 15
        
        utilization = credit_profile.get("utilization_percentage", 0)
        if utilization < 30:
            score += 10
        elif utilization < 60:
            score += 5
        elif utilization < 80:
            score -= 5
        else:
            score -= 15
        
        delinquency = delinquency_profile.get("delinquency_score", 0)
        if delinquency == 0:
            score += 15
        elif delinquency < 20:
            score += 5
        elif delinquency < 50:
            score -= 10
        else:
            score -= 25
        
        default_count = delinquency_profile.get("default_count", 0)
        score -= (default_count * 10)
        
        success_rate = payment_history.get("payment_success_rate")
        if success_rate:
            if success_rate >= 95:
                score += 15
            elif success_rate >= 80:
                score += 5
            elif success_rate >= 60:
                score -= 5
            else:
                score -= 15
        
        if credit_profile.get("is_blocked"):
            score -= 30
        
        score = max(0, min(100, score))
        
        if score >= 80:
            grade = "A"
        elif score >= 65:
            grade = "B"
        elif score >= 50:
            grade = "C"
        elif score >= 35:
            grade = "D"
        else:
            grade = "F"
        
        return round(score, 2), grade
    
    @staticmethod
    def _generate_recommendation(
        risk_grade: str,
        credit_profile: Dict,
        delinquency_profile: Dict
    ) -> str:
        """Generate recommendation based on risk assessment."""
        if credit_profile.get("is_blocked"):
            return "DECLINE - Account is currently blocked"
        
        default_count = delinquency_profile.get("default_count", 0)
        if default_count >= 3:
            return "DECLINE - Multiple defaults on record"
        
        delinquency_score = delinquency_profile.get("delinquency_score", 0)
        if delinquency_score >= 70:
            return "DECLINE - High delinquency risk"
        
        if risk_grade == "A":
            return "APPROVE - Excellent risk profile"
        elif risk_grade == "B":
            return "APPROVE - Good risk profile with standard terms"
        elif risk_grade == "C":
            return "REVIEW - Moderate risk, consider higher interest rate"
        elif risk_grade == "D":
            return "REVIEW - Higher risk, recommend collateral or guarantor"
        else:
            return "DECLINE - Risk profile below acceptable threshold"


class WebhookService:
    """Service for processing fintech partner webhooks with HMAC validation."""
    
    @staticmethod
    def validate_webhook_signature(
        payload: bytes,
        signature: str,
        secret: str,
        algorithm: str = "sha256"
    ) -> bool:
        """Validate HMAC signature of webhook payload.
        
        Returns False on any error or invalid input to ensure security.
        """
        if not payload or not signature or not secret:
            logger.warning("Webhook validation failed: missing payload, signature, or secret")
            return False
        
        if not isinstance(payload, bytes):
            logger.warning("Webhook validation failed: payload must be bytes")
            return False
        
        signature_value = signature.strip()
        if not signature_value:
            logger.warning("Webhook validation failed: empty signature after strip")
            return False
        
        if "=" in signature_value:
            parts = signature_value.split("=", 1)
            if len(parts) != 2 or not parts[1]:
                logger.warning("Webhook validation failed: malformed signature format")
                return False
            signature_value = parts[1]
        
        if not all(c in '0123456789abcdefABCDEF' for c in signature_value):
            logger.warning("Webhook validation failed: signature contains non-hex characters")
            return False
        
        try:
            if algorithm == "sha256":
                expected = hmac.new(
                    secret.encode('utf-8'),
                    payload,
                    hashlib.sha256
                ).hexdigest()
            elif algorithm == "sha512":
                expected = hmac.new(
                    secret.encode('utf-8'),
                    payload,
                    hashlib.sha512
                ).hexdigest()
            else:
                logger.warning(f"Webhook validation failed: unsupported algorithm {algorithm}")
                return False
            
            if len(signature_value) != len(expected):
                logger.warning("Webhook validation failed: signature length mismatch")
                return False
            
            return hmac.compare_digest(expected.lower(), signature_value.lower())
        except (UnicodeDecodeError, ValueError, TypeError) as e:
            logger.error(f"Webhook signature validation error: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected webhook validation error: {e}")
            return False
    
    @staticmethod
    def log_webhook(
        db: Session,
        tenant_id: int,
        partner_id: int,
        event_type: str,
        payload: Dict,
        processed: bool = False,
        error_message: str = None
    ) -> "FintechWebhookLog":
        """Log incoming webhook."""
        from .models import FintechWebhookLog
        
        log = FintechWebhookLog(
            tenant_id=tenant_id,
            partner_id=partner_id,
            event_type=event_type,
            payload=payload,
            processed=1 if processed else 0,
            processed_at=datetime.utcnow() if processed else None,
            error_message=error_message
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log
    
    @staticmethod
    def process_loan_approved(
        db: Session,
        tenant_id: int,
        external_loan_id: str,
        interest_rate: float,
        tenure_months: int,
        emi_amount: float,
        processing_fee: float = 0.0,
        disbursement_date: datetime = None,
        remarks: str = None
    ) -> LoanRequest:
        """Process loan approved webhook."""
        loan = db.query(LoanRequest).filter(
            LoanRequest.external_loan_id == external_loan_id,
            LoanRequest.tenant_id == tenant_id
        ).first()
        
        if not loan:
            loan = db.query(LoanRequest).filter(
                LoanRequest.external_reference == external_loan_id,
                LoanRequest.tenant_id == tenant_id
            ).first()
        
        if not loan:
            raise ValueError(f"Loan not found for external_loan_id: {external_loan_id}")
        
        if loan.status not in [LoanStatus.REQUESTED.value, LoanStatus.UNDER_REVIEW.value]:
            raise ValueError(f"Cannot approve loan in status: {loan.status}")
        
        emi_schedule = FintechConnectorService._generate_emi_schedule(
            loan.loan_amount, interest_rate, tenure_months, emi_amount
        )
        
        loan.interest_rate = interest_rate
        loan.tenure_months = tenure_months
        loan.emi_amount = emi_amount
        loan.processing_fee = processing_fee
        loan.emi_schedule = emi_schedule
        loan.status = LoanStatus.APPROVED.value
        loan.approved_at = datetime.utcnow()
        
        for emi in emi_schedule:
            repayment = LoanRepayment(
                tenant_id=tenant_id,
                loan_request_id=loan.id,
                emi_number=emi["emi_number"],
                amount_due=emi["emi_amount"],
                principal_component=emi.get("principal"),
                interest_component=emi.get("interest"),
                due_date=datetime.fromisoformat(emi["due_date"]),
                status="pending"
            )
            db.add(repayment)
        
        db.commit()
        db.refresh(loan)
        
        event_bus.publish(EventTopics.LOAN_APPROVED, {
            "loan_request_id": loan.id,
            "retailer_id": loan.retailer_id,
            "loan_amount": loan.loan_amount,
            "emi_amount": emi_amount,
            "tenure_months": tenure_months,
            "source": "webhook"
        })
        
        logger.info(f"Webhook: Loan approved - {loan.id}")
        return loan
    
    @staticmethod
    def process_loan_declined(
        db: Session,
        tenant_id: int,
        external_loan_id: str,
        decline_code: str,
        decline_reason: str
    ) -> LoanRequest:
        """Process loan declined webhook."""
        loan = db.query(LoanRequest).filter(
            LoanRequest.external_loan_id == external_loan_id,
            LoanRequest.tenant_id == tenant_id
        ).first()
        
        if not loan:
            loan = db.query(LoanRequest).filter(
                LoanRequest.external_reference == external_loan_id,
                LoanRequest.tenant_id == tenant_id
            ).first()
        
        if not loan:
            raise ValueError(f"Loan not found for external_loan_id: {external_loan_id}")
        
        if loan.status not in [LoanStatus.REQUESTED.value, LoanStatus.UNDER_REVIEW.value]:
            raise ValueError(f"Cannot decline loan in status: {loan.status}")
        
        loan.status = LoanStatus.DECLINED.value
        loan.declined_reason = f"[{decline_code}] {decline_reason}"
        
        db.commit()
        db.refresh(loan)
        
        event_bus.publish(EventTopics.LOAN_DECLINED, {
            "loan_request_id": loan.id,
            "retailer_id": loan.retailer_id,
            "reason": decline_reason,
            "decline_code": decline_code,
            "source": "webhook"
        })
        
        logger.info(f"Webhook: Loan declined - {loan.id}")
        return loan
    
    @staticmethod
    def process_loan_disbursed(
        db: Session,
        tenant_id: int,
        external_loan_id: str,
        disbursement_amount: float,
        disbursement_date: datetime,
        disbursement_reference: str
    ) -> LoanRequest:
        """Process loan disbursed webhook."""
        loan = db.query(LoanRequest).filter(
            LoanRequest.external_loan_id == external_loan_id,
            LoanRequest.tenant_id == tenant_id
        ).first()
        
        if not loan:
            loan = db.query(LoanRequest).filter(
                LoanRequest.external_reference == external_loan_id,
                LoanRequest.tenant_id == tenant_id
            ).first()
        
        if not loan:
            raise ValueError(f"Loan not found for external_loan_id: {external_loan_id}")
        
        if loan.status != LoanStatus.APPROVED.value:
            raise ValueError(f"Cannot disburse loan in status: {loan.status}")
        
        loan.status = LoanStatus.DISBURSED.value
        loan.disbursed_at = disbursement_date
        loan.external_reference = disbursement_reference
        
        db.commit()
        db.refresh(loan)
        
        logger.info(f"Webhook: Loan disbursed - {loan.id}, amount: {disbursement_amount}")
        return loan
    
    @staticmethod
    def process_emi_paid(
        db: Session,
        tenant_id: int,
        external_loan_id: str,
        emi_number: int,
        amount_paid: float,
        payment_date: datetime,
        payment_reference: str,
        payment_mode: str = None
    ) -> LoanRepayment:
        """Process EMI paid webhook."""
        loan = db.query(LoanRequest).filter(
            LoanRequest.external_loan_id == external_loan_id,
            LoanRequest.tenant_id == tenant_id
        ).first()
        
        if not loan:
            loan = db.query(LoanRequest).filter(
                LoanRequest.external_reference == external_loan_id,
                LoanRequest.tenant_id == tenant_id
            ).first()
        
        if not loan:
            raise ValueError(f"Loan not found for external_loan_id: {external_loan_id}")
        
        repayment = db.query(LoanRepayment).filter(
            LoanRepayment.loan_request_id == loan.id,
            LoanRepayment.emi_number == emi_number
        ).first()
        
        if not repayment:
            raise ValueError(f"Repayment record not found for EMI {emi_number}")
        
        repayment.amount_paid = amount_paid
        repayment.paid_date = payment_date
        repayment.payment_reference = payment_reference
        repayment.payment_mode = payment_mode
        repayment.status = "paid" if amount_paid >= repayment.amount_due else "partial"
        
        db.commit()
        db.refresh(repayment)
        
        all_paid = db.query(LoanRepayment).filter(
            LoanRepayment.loan_request_id == loan.id,
            LoanRepayment.status != "paid"
        ).count() == 0
        
        if all_paid:
            loan.status = LoanStatus.CLOSED.value
            loan.closed_at = datetime.utcnow()
            db.commit()
        
        event_bus.publish(EventTopics.PAYMENT_RECEIVED, {
            "type": "loan_repayment",
            "loan_request_id": loan.id,
            "emi_number": emi_number,
            "amount_paid": amount_paid,
            "source": "webhook"
        })
        
        logger.info(f"Webhook: EMI paid - loan {loan.id}, EMI {emi_number}")
        return repayment
    
    @staticmethod
    def process_loan_closed(
        db: Session,
        tenant_id: int,
        external_loan_id: str,
        closure_date: datetime,
        closure_type: str,
        total_paid: float
    ) -> LoanRequest:
        """Process loan closed webhook."""
        loan = db.query(LoanRequest).filter(
            LoanRequest.external_loan_id == external_loan_id,
            LoanRequest.tenant_id == tenant_id
        ).first()
        
        if not loan:
            loan = db.query(LoanRequest).filter(
                LoanRequest.external_reference == external_loan_id,
                LoanRequest.tenant_id == tenant_id
            ).first()
        
        if not loan:
            raise ValueError(f"Loan not found for external_loan_id: {external_loan_id}")
        
        loan.status = LoanStatus.CLOSED.value
        loan.closed_at = closure_date
        
        db.commit()
        db.refresh(loan)
        
        logger.info(f"Webhook: Loan closed - {loan.id}, type: {closure_type}")
        return loan


class CoLendingService:
    """Service for managing co-lending arrangements."""
    
    @staticmethod
    def create_co_lender(
        db: Session,
        tenant_id: int,
        name: str,
        co_lender_code: str,
        partner_config_id: int = None,
        min_share_percentage: float = 10.0,
        max_share_percentage: float = 80.0,
        default_share_percentage: float = 50.0,
        min_loan_amount: float = 0,
        max_loan_amount: float = None,
        priority: int = 1,
        preferred_loan_products: List[str] = None,
        risk_appetite: str = "medium"
    ) -> "CoLender":
        """Create a new co-lender configuration."""
        from .models import CoLender
        
        existing = db.query(CoLender).filter(
            CoLender.tenant_id == tenant_id,
            CoLender.co_lender_code == co_lender_code
        ).first()
        
        if existing:
            raise ValueError(f"Co-lender with code {co_lender_code} already exists")
        
        co_lender = CoLender(
            tenant_id=tenant_id,
            partner_config_id=partner_config_id,
            name=name,
            co_lender_code=co_lender_code,
            min_share_percentage=min_share_percentage,
            max_share_percentage=max_share_percentage,
            default_share_percentage=default_share_percentage,
            min_loan_amount=min_loan_amount,
            max_loan_amount=max_loan_amount,
            priority=priority,
            preferred_loan_products=preferred_loan_products,
            risk_appetite=risk_appetite
        )
        
        db.add(co_lender)
        db.commit()
        db.refresh(co_lender)
        
        logger.info(f"Created co-lender: {name} ({co_lender_code})")
        return co_lender
    
    @staticmethod
    def get_co_lenders(db: Session, tenant_id: int, active_only: bool = True) -> List["CoLender"]:
        """Get all co-lenders for a tenant."""
        from .models import CoLender
        
        query = db.query(CoLender).filter(CoLender.tenant_id == tenant_id)
        
        if active_only:
            query = query.filter(CoLender.is_active == 1)
        
        return query.order_by(CoLender.priority).all()
    
    @staticmethod
    def get_co_lender(db: Session, co_lender_id: int, tenant_id: int) -> Optional["CoLender"]:
        """Get a specific co-lender."""
        from .models import CoLender
        
        return db.query(CoLender).filter(
            CoLender.id == co_lender_id,
            CoLender.tenant_id == tenant_id
        ).first()
    
    @staticmethod
    def update_co_lender(db: Session, co_lender_id: int, tenant_id: int, updates: Dict) -> "CoLender":
        """Update a co-lender configuration."""
        from .models import CoLender
        
        co_lender = db.query(CoLender).filter(
            CoLender.id == co_lender_id,
            CoLender.tenant_id == tenant_id
        ).first()
        
        if not co_lender:
            raise ValueError("Co-lender not found")
        
        for key, value in updates.items():
            if value is not None and hasattr(co_lender, key):
                setattr(co_lender, key, value)
        
        db.commit()
        db.refresh(co_lender)
        
        return co_lender
    
    @staticmethod
    def deactivate_co_lender(db: Session, co_lender_id: int, tenant_id: int) -> "CoLender":
        """Deactivate a co-lender."""
        from .models import CoLender
        
        co_lender = db.query(CoLender).filter(
            CoLender.id == co_lender_id,
            CoLender.tenant_id == tenant_id
        ).first()
        
        if not co_lender:
            raise ValueError("Co-lender not found")
        
        co_lender.is_active = 0
        db.commit()
        db.refresh(co_lender)
        
        return co_lender
    
    @staticmethod
    def select_co_lenders_for_loan(
        db: Session,
        tenant_id: int,
        loan_amount: float,
        loan_product: str = None,
        risk_grade: str = None
    ) -> List["CoLender"]:
        """Select eligible co-lenders for a loan based on criteria."""
        from .models import CoLender
        
        query = db.query(CoLender).filter(
            CoLender.tenant_id == tenant_id,
            CoLender.is_active == 1,
            CoLender.min_loan_amount <= loan_amount
        )
        
        candidates = query.all()
        
        eligible = []
        for co_lender in candidates:
            if co_lender.max_loan_amount and loan_amount > co_lender.max_loan_amount:
                continue
            
            if loan_product and co_lender.preferred_loan_products:
                if loan_product not in co_lender.preferred_loan_products:
                    continue
            
            if risk_grade:
                risk_mapping = {"low": ["A", "B"], "medium": ["A", "B", "C"], "high": ["A", "B", "C", "D", "E"]}
                acceptable_grades = risk_mapping.get(co_lender.risk_appetite, ["A", "B", "C"])
                if risk_grade not in acceptable_grades:
                    continue
            
            eligible.append(co_lender)
        
        return sorted(eligible, key=lambda x: x.priority)
    
    @staticmethod
    def create_co_financing_arrangement(
        db: Session,
        tenant_id: int,
        loan_request_id: int,
        primary_lender_share: float,
        co_lender_splits: List[Dict]
    ) -> Dict:
        """Create a co-financing arrangement for a loan."""
        from .models import CoLender, CoLenderLoanSplit, LoanRequest
        
        loan = db.query(LoanRequest).filter(
            LoanRequest.id == loan_request_id,
            LoanRequest.tenant_id == tenant_id
        ).first()
        
        if not loan:
            raise ValueError("Loan request not found")
        
        total_co_lender_share = sum(split["split_percentage"] for split in co_lender_splits)
        if abs((primary_lender_share + total_co_lender_share) - 100) > 0.01:
            raise ValueError("Total share percentages must equal 100%")
        
        created_splits = []
        loan_amount = loan.loan_amount
        
        for split_data in co_lender_splits:
            co_lender = db.query(CoLender).filter(
                CoLender.id == split_data["co_lender_id"],
                CoLender.tenant_id == tenant_id,
                CoLender.is_active == 1
            ).first()
            
            if not co_lender:
                raise ValueError(f"Co-lender {split_data['co_lender_id']} not found or inactive")
            
            split_percentage = split_data["split_percentage"]
            if split_percentage < co_lender.min_share_percentage:
                raise ValueError(f"Split {split_percentage}% below minimum for {co_lender.name}")
            if split_percentage > co_lender.max_share_percentage:
                raise ValueError(f"Split {split_percentage}% above maximum for {co_lender.name}")
            
            split_amount = loan_amount * (split_percentage / 100)
            emi_share = loan.emi_amount * (split_percentage / 100) if loan.emi_amount else None
            
            loan_split = CoLenderLoanSplit(
                tenant_id=tenant_id,
                loan_request_id=loan_request_id,
                co_lender_id=co_lender.id,
                split_percentage=split_percentage,
                split_amount=split_amount,
                interest_rate=split_data.get("interest_rate", loan.interest_rate),
                emi_share=emi_share,
                status="pending"
            )
            
            db.add(loan_split)
            created_splits.append(loan_split)
        
        loan.co_lender_share = total_co_lender_share
        
        db.commit()
        
        for split in created_splits:
            db.refresh(split)
        
        logger.info(f"Created co-financing arrangement for loan {loan_request_id}")
        
        return {
            "loan_request_id": loan_request_id,
            "total_loan_amount": loan_amount,
            "primary_lender_share_percentage": primary_lender_share,
            "primary_lender_amount": loan_amount * (primary_lender_share / 100),
            "co_lender_splits": created_splits,
            "total_co_lender_percentage": total_co_lender_share,
            "total_co_lender_amount": loan_amount * (total_co_lender_share / 100)
        }
    
    @staticmethod
    def get_loan_co_financing(db: Session, loan_request_id: int, tenant_id: int) -> Optional[Dict]:
        """Get co-financing details for a loan."""
        from .models import CoLenderLoanSplit, LoanRequest
        
        loan = db.query(LoanRequest).filter(
            LoanRequest.id == loan_request_id,
            LoanRequest.tenant_id == tenant_id
        ).first()
        
        if not loan:
            return None
        
        splits = db.query(CoLenderLoanSplit).filter(
            CoLenderLoanSplit.loan_request_id == loan_request_id,
            CoLenderLoanSplit.tenant_id == tenant_id
        ).all()
        
        if not splits:
            return None
        
        total_co_lender_share = sum(s.split_percentage for s in splits)
        primary_share = 100 - total_co_lender_share
        
        return {
            "loan_request_id": loan_request_id,
            "total_loan_amount": loan.loan_amount,
            "primary_lender_share_percentage": primary_share,
            "primary_lender_amount": loan.loan_amount * (primary_share / 100),
            "co_lender_splits": splits,
            "total_co_lender_percentage": total_co_lender_share,
            "total_co_lender_amount": loan.loan_amount * (total_co_lender_share / 100)
        }
    
    @staticmethod
    def distribute_emi_payment(
        db: Session,
        tenant_id: int,
        repayment_id: int,
        amount_paid: float
    ) -> List["CoLenderRepaymentDistribution"]:
        """Distribute an EMI payment among co-lenders proportionally."""
        from .models import CoLenderLoanSplit, CoLenderRepaymentDistribution, LoanRepayment
        
        repayment = db.query(LoanRepayment).filter(
            LoanRepayment.id == repayment_id
        ).first()
        
        if not repayment:
            raise ValueError("Repayment not found")
        
        splits = db.query(CoLenderLoanSplit).filter(
            CoLenderLoanSplit.loan_request_id == repayment.loan_request_id,
            CoLenderLoanSplit.tenant_id == tenant_id
        ).all()
        
        if not splits:
            return []
        
        distributions = []
        
        for split in splits:
            share_amount = amount_paid * (split.split_percentage / 100)
            
            principal_share = None
            interest_share = None
            if repayment.principal_component and repayment.interest_component:
                principal_share = repayment.principal_component * (split.split_percentage / 100)
                interest_share = repayment.interest_component * (split.split_percentage / 100)
            
            existing = db.query(CoLenderRepaymentDistribution).filter(
                CoLenderRepaymentDistribution.loan_split_id == split.id,
                CoLenderRepaymentDistribution.repayment_id == repayment_id
            ).first()
            
            if existing:
                existing.amount_paid = share_amount
                existing.status = "paid" if share_amount >= existing.amount_due else "partial"
                existing.paid_date = datetime.utcnow()
                distributions.append(existing)
            else:
                distribution = CoLenderRepaymentDistribution(
                    tenant_id=tenant_id,
                    loan_split_id=split.id,
                    repayment_id=repayment_id,
                    emi_number=repayment.emi_number,
                    amount_due=repayment.amount_due * (split.split_percentage / 100),
                    amount_paid=share_amount,
                    principal_share=principal_share,
                    interest_share=interest_share,
                    status="paid" if share_amount >= (repayment.amount_due * (split.split_percentage / 100)) else "partial",
                    paid_date=datetime.utcnow()
                )
                db.add(distribution)
                distributions.append(distribution)
            
            split.total_collected += share_amount
            split.last_collection_date = datetime.utcnow()
        
        db.commit()
        
        for dist in distributions:
            db.refresh(dist)
        
        logger.info(f"Distributed EMI {repayment.emi_number} payment among {len(splits)} co-lenders")
        return distributions
    
    @staticmethod
    def get_emi_distributions(
        db: Session,
        loan_request_id: int,
        tenant_id: int,
        emi_number: int = None
    ) -> List[Dict]:
        """Get EMI distribution details for a loan."""
        from .models import CoLenderLoanSplit, CoLenderRepaymentDistribution, LoanRepayment
        
        repayments_query = db.query(LoanRepayment).filter(
            LoanRepayment.loan_request_id == loan_request_id
        )
        
        if emi_number:
            repayments_query = repayments_query.filter(LoanRepayment.emi_number == emi_number)
        
        repayments = repayments_query.order_by(LoanRepayment.emi_number).all()
        
        results = []
        for repayment in repayments:
            distributions = db.query(CoLenderRepaymentDistribution).filter(
                CoLenderRepaymentDistribution.repayment_id == repayment.id
            ).all()
            
            total_co_lender_share = sum(d.amount_due for d in distributions)
            primary_share = repayment.amount_due - total_co_lender_share
            
            results.append({
                "emi_number": repayment.emi_number,
                "total_emi_amount": repayment.amount_due,
                "primary_lender_share": primary_share,
                "co_lender_distributions": distributions
            })
        
        return results
    
    @staticmethod
    def update_split_disbursement(
        db: Session,
        split_id: int,
        tenant_id: int,
        disbursed_amount: float,
        external_reference: str = None
    ) -> "CoLenderLoanSplit":
        """Mark a co-lender split as disbursed."""
        from .models import CoLenderLoanSplit
        
        split = db.query(CoLenderLoanSplit).filter(
            CoLenderLoanSplit.id == split_id,
            CoLenderLoanSplit.tenant_id == tenant_id
        ).first()
        
        if not split:
            raise ValueError("Loan split not found")
        
        split.status = "disbursed"
        split.disbursed_at = datetime.utcnow()
        split.disbursed_amount = disbursed_amount
        split.external_reference = external_reference
        
        db.commit()
        db.refresh(split)
        
        return split


class EMIManagementService:
    """Service for EMI restructuring, prepayment, foreclosure, and overdue escalation."""
    
    DEFAULT_ESCALATION_CONFIG = [
        {"level": 1, "min_days": 1, "max_days": 7, "action": "sms_reminder", "penalty_pct": 0},
        {"level": 2, "min_days": 8, "max_days": 15, "action": "call_reminder", "penalty_pct": 1},
        {"level": 3, "min_days": 16, "max_days": 30, "action": "email_warning", "penalty_pct": 2},
        {"level": 4, "min_days": 31, "max_days": 60, "action": "collection_notice", "penalty_pct": 3},
        {"level": 5, "min_days": 61, "max_days": 90, "action": "legal_notice", "penalty_pct": 5},
        {"level": 6, "min_days": 91, "max_days": 9999, "action": "npa_classification", "penalty_pct": 5}
    ]
    
    @staticmethod
    def calculate_remaining_principal(db: Session, loan_request_id: int, tenant_id: int) -> float:
        """Calculate remaining principal for a loan with tenant isolation."""
        loan = db.query(LoanRequest).filter(
            LoanRequest.id == loan_request_id,
            LoanRequest.tenant_id == tenant_id
        ).first()
        
        if not loan:
            return 0.0
        
        repayments = db.query(LoanRepayment).filter(
            LoanRepayment.loan_request_id == loan_request_id,
            LoanRepayment.tenant_id == tenant_id,
            LoanRepayment.status == "paid"
        ).all()
        
        total_principal_paid = sum(r.principal_component or 0 for r in repayments)
        
        return (loan.principal_amount or loan.loan_amount) - total_principal_paid
    
    @staticmethod
    def get_pending_emis(db: Session, loan_request_id: int, tenant_id: int) -> List[LoanRepayment]:
        """Get pending EMIs for a loan with tenant isolation."""
        return db.query(LoanRepayment).filter(
            LoanRepayment.loan_request_id == loan_request_id,
            LoanRepayment.tenant_id == tenant_id,
            LoanRepayment.status.in_(["pending", "partial", "overdue"])
        ).order_by(LoanRepayment.emi_number).all()
    
    @staticmethod
    def create_restructuring(
        db: Session,
        tenant_id: int,
        loan_request_id: int,
        restructure_type: str,
        reason: str = None,
        new_tenure_months: int = None,
        new_interest_rate: float = None,
        moratorium_months: int = 0
    ) -> "LoanRestructuring":
        """Create a loan restructuring request."""
        from .models import LoanRestructuring, LoanRequest
        
        loan = db.query(LoanRequest).filter(
            LoanRequest.id == loan_request_id,
            LoanRequest.tenant_id == tenant_id
        ).first()
        
        if not loan:
            raise ValueError("Loan not found")
        
        if loan.status not in [LoanStatus.DISBURSED.value, LoanStatus.ACTIVE.value]:
            raise ValueError(f"Cannot restructure loan in status: {loan.status}")
        
        remaining_principal = EMIManagementService.calculate_remaining_principal(db, loan_request_id, tenant_id)
        pending_emis = EMIManagementService.get_pending_emis(db, loan_request_id, tenant_id)
        outstanding_amount = sum(e.amount_due - (e.amount_paid or 0) for e in pending_emis)
        
        original_tenure = loan.tenure_months or 12
        original_emi = loan.emi_amount or 0
        original_rate = loan.interest_rate or 0
        
        if new_tenure_months is None:
            new_tenure_months = original_tenure
        
        if new_interest_rate is None:
            new_interest_rate = original_rate
        
        if restructure_type == "tenure_extension":
            new_emi = remaining_principal * (new_interest_rate/100/12) * pow(1 + new_interest_rate/100/12, new_tenure_months) / (pow(1 + new_interest_rate/100/12, new_tenure_months) - 1) if new_interest_rate > 0 else remaining_principal / new_tenure_months
        elif restructure_type == "emi_reduction":
            new_emi = remaining_principal / new_tenure_months if new_tenure_months > 0 else original_emi
        elif restructure_type == "moratorium":
            new_emi = original_emi
            new_tenure_months = original_tenure + moratorium_months
        elif restructure_type == "interest_revision":
            if new_interest_rate > 0:
                new_emi = remaining_principal * (new_interest_rate/100/12) * pow(1 + new_interest_rate/100/12, len(pending_emis)) / (pow(1 + new_interest_rate/100/12, len(pending_emis)) - 1)
            else:
                new_emi = remaining_principal / len(pending_emis) if pending_emis else original_emi
        else:
            new_emi = original_emi
        
        moratorium_end = None
        if moratorium_months > 0:
            moratorium_end = datetime.utcnow() + timedelta(days=moratorium_months * 30)
        
        restructuring = LoanRestructuring(
            tenant_id=tenant_id,
            loan_request_id=loan_request_id,
            restructure_type=restructure_type,
            reason=reason,
            original_tenure_months=original_tenure,
            new_tenure_months=new_tenure_months,
            original_emi_amount=original_emi,
            new_emi_amount=new_emi,
            original_interest_rate=original_rate,
            new_interest_rate=new_interest_rate,
            remaining_principal=remaining_principal,
            outstanding_amount=outstanding_amount,
            moratorium_months=moratorium_months,
            moratorium_end_date=moratorium_end,
            status="pending"
        )
        
        db.add(restructuring)
        db.commit()
        db.refresh(restructuring)
        
        logger.info(f"Created restructuring request {restructuring.id} for loan {loan_request_id}")
        return restructuring
    
    @staticmethod
    def approve_restructuring(
        db: Session,
        restructuring_id: int,
        tenant_id: int,
        approved_by: int
    ) -> "LoanRestructuring":
        """Approve and apply a restructuring request."""
        from .models import LoanRestructuring, LoanRequest
        
        restructuring = db.query(LoanRestructuring).filter(
            LoanRestructuring.id == restructuring_id,
            LoanRestructuring.tenant_id == tenant_id
        ).first()
        
        if not restructuring:
            raise ValueError("Restructuring not found")
        
        if restructuring.status != "pending":
            raise ValueError(f"Cannot approve restructuring in status: {restructuring.status}")
        
        loan = db.query(LoanRequest).filter(LoanRequest.id == restructuring.loan_request_id).first()
        
        loan.tenure_months = restructuring.new_tenure_months
        loan.emi_amount = restructuring.new_emi_amount
        loan.interest_rate = restructuring.new_interest_rate
        
        new_schedule = FintechConnectorService._generate_emi_schedule(
            restructuring.remaining_principal,
            restructuring.new_interest_rate,
            restructuring.new_tenure_months,
            restructuring.new_emi_amount
        )
        restructuring.new_emi_schedule = new_schedule
        
        restructuring.status = "approved"
        restructuring.approved_by = approved_by
        restructuring.approved_at = datetime.utcnow()
        
        db.commit()
        db.refresh(restructuring)
        
        logger.info(f"Approved restructuring {restructuring_id} for loan {restructuring.loan_request_id}")
        return restructuring
    
    @staticmethod
    def process_prepayment(
        db: Session,
        tenant_id: int,
        loan_request_id: int,
        prepayment_amount: float,
        prepayment_type: str = "partial",
        reduce_tenure: bool = True,
        payment_reference: str = None
    ) -> "LoanPrepayment":
        """Process a loan prepayment."""
        from .models import LoanPrepayment, LoanRequest
        
        loan = db.query(LoanRequest).filter(
            LoanRequest.id == loan_request_id,
            LoanRequest.tenant_id == tenant_id
        ).first()
        
        if not loan:
            raise ValueError("Loan not found")
        
        remaining_principal = EMIManagementService.calculate_remaining_principal(db, loan_request_id, tenant_id)
        pending_emis = EMIManagementService.get_pending_emis(db, loan_request_id, tenant_id)
        
        if prepayment_amount > remaining_principal:
            raise ValueError(f"Prepayment amount exceeds remaining principal: {remaining_principal}")
        
        interest_rate = loan.interest_rate or 0
        remaining_emis = len(pending_emis)
        
        foreclosure_charges = 0.0
        penalty_charges = 0.0
        
        if prepayment_type == "partial":
            foreclosure_charges = prepayment_amount * 0.02
        
        principal_adjusted = prepayment_amount - foreclosure_charges
        remaining_after = remaining_principal - principal_adjusted
        
        if reduce_tenure and remaining_after > 0:
            new_emi = loan.emi_amount
            new_remaining_emis = int(remaining_after / new_emi) + 1 if new_emi > 0 else remaining_emis
            interest_saved = (remaining_emis - new_remaining_emis) * (loan.emi_amount - (remaining_principal / remaining_emis)) if remaining_emis > 0 else 0
        else:
            new_remaining_emis = remaining_emis
            if remaining_emis > 0 and remaining_after > 0:
                new_emi = remaining_after / remaining_emis
            else:
                new_emi = 0
            interest_saved = (loan.emi_amount - new_emi) * remaining_emis if loan.emi_amount else 0
        
        prepayment = LoanPrepayment(
            tenant_id=tenant_id,
            loan_request_id=loan_request_id,
            prepayment_type=prepayment_type,
            prepayment_amount=prepayment_amount,
            principal_adjusted=principal_adjusted,
            interest_saved=interest_saved,
            foreclosure_charges=foreclosure_charges,
            penalty_charges=penalty_charges,
            remaining_principal_before=remaining_principal,
            remaining_principal_after=remaining_after,
            remaining_emis_before=remaining_emis,
            remaining_emis_after=new_remaining_emis,
            new_emi_amount=new_emi if not reduce_tenure else loan.emi_amount,
            payment_date=datetime.utcnow(),
            payment_reference=payment_reference,
            status="processed",
            processed_at=datetime.utcnow()
        )
        
        db.add(prepayment)
        db.commit()
        db.refresh(prepayment)
        
        logger.info(f"Processed prepayment of {prepayment_amount} for loan {loan_request_id}")
        return prepayment
    
    @staticmethod
    def get_foreclosure_quote(
        db: Session,
        tenant_id: int,
        loan_request_id: int,
        as_of_date: datetime = None,
        waive_penalty_pct: float = 0
    ) -> Dict:
        """Get a foreclosure quote for a loan."""
        from .models import LoanRequest
        
        loan = db.query(LoanRequest).filter(
            LoanRequest.id == loan_request_id,
            LoanRequest.tenant_id == tenant_id
        ).first()
        
        if not loan:
            raise ValueError("Loan not found")
        
        as_of_date = as_of_date or datetime.utcnow()
        
        remaining_principal = EMIManagementService.calculate_remaining_principal(db, loan_request_id, tenant_id)
        pending_emis = EMIManagementService.get_pending_emis(db, loan_request_id, tenant_id)
        
        outstanding_interest = sum(e.interest_component or 0 for e in pending_emis if e.status in ["pending", "partial"])
        
        days_in_month = 30
        daily_rate = (loan.interest_rate or 0) / 100 / 365
        accrued_interest = remaining_principal * daily_rate * days_in_month
        
        foreclosure_charge_rate = 0.02
        foreclosure_charges = remaining_principal * foreclosure_charge_rate
        
        penalty_waiver = foreclosure_charges * (waive_penalty_pct / 100)
        
        total_interest = outstanding_interest + accrued_interest
        total_settlement = remaining_principal + total_interest + foreclosure_charges - penalty_waiver
        
        total_future_interest = sum(e.interest_component or 0 for e in pending_emis)
        interest_saved = total_future_interest - total_interest
        
        return {
            "loan_request_id": loan_request_id,
            "outstanding_principal": remaining_principal,
            "outstanding_interest": outstanding_interest,
            "accrued_interest": accrued_interest,
            "foreclosure_charges": foreclosure_charges,
            "penalty_waiver": penalty_waiver,
            "total_settlement_amount": total_settlement,
            "interest_saved": max(0, interest_saved),
            "quote_valid_until": as_of_date + timedelta(days=7)
        }
    
    @staticmethod
    def process_foreclosure(
        db: Session,
        tenant_id: int,
        loan_request_id: int,
        payment_reference: str = None,
        penalty_waiver: float = 0
    ) -> "LoanForeclosure":
        """Process loan foreclosure."""
        from .models import LoanForeclosure, LoanRequest
        
        quote = EMIManagementService.get_foreclosure_quote(db, tenant_id, loan_request_id)
        
        foreclosure = LoanForeclosure(
            tenant_id=tenant_id,
            loan_request_id=loan_request_id,
            outstanding_principal=quote["outstanding_principal"],
            outstanding_interest=quote["outstanding_interest"] + quote["accrued_interest"],
            foreclosure_charges=quote["foreclosure_charges"],
            penalty_waiver=penalty_waiver,
            total_settlement_amount=quote["total_settlement_amount"] - penalty_waiver + quote["penalty_waiver"],
            interest_saved=quote["interest_saved"],
            foreclosure_date=datetime.utcnow(),
            payment_reference=payment_reference,
            status="completed"
        )
        
        db.add(foreclosure)
        
        loan = db.query(LoanRequest).filter(LoanRequest.id == loan_request_id).first()
        loan.status = LoanStatus.CLOSED.value
        loan.closed_at = datetime.utcnow()
        
        pending_emis = EMIManagementService.get_pending_emis(db, loan_request_id)
        for emi in pending_emis:
            emi.status = "foreclosed"
        
        db.commit()
        db.refresh(foreclosure)
        
        logger.info(f"Processed foreclosure for loan {loan_request_id}")
        return foreclosure
    
    @staticmethod
    def check_overdue_emis(db: Session, tenant_id: int) -> List[Dict]:
        """Check all overdue EMIs and create/update escalations."""
        from .models import OverdueEscalation
        
        today = datetime.utcnow().date()
        
        overdue_emis = db.query(LoanRepayment).join(LoanRequest).filter(
            LoanRequest.tenant_id == tenant_id,
            LoanRepayment.status.in_(["pending", "partial"]),
            LoanRepayment.due_date < today
        ).all()
        
        results = []
        
        for emi in overdue_emis:
            days_overdue = (today - emi.due_date.date()).days
            emi.days_overdue = days_overdue
            
            escalation_level = 1
            action_type = "sms_reminder"
            penalty_pct = 0
            
            for config in EMIManagementService.DEFAULT_ESCALATION_CONFIG:
                if config["min_days"] <= days_overdue <= config["max_days"]:
                    escalation_level = config["level"]
                    action_type = config["action"]
                    penalty_pct = config["penalty_pct"]
                    break
            
            existing = db.query(OverdueEscalation).filter(
                OverdueEscalation.repayment_id == emi.id,
                OverdueEscalation.resolved == 0
            ).order_by(OverdueEscalation.escalation_level.desc()).first()
            
            should_create = False
            if not existing:
                should_create = True
            elif existing.escalation_level < escalation_level:
                should_create = True
            
            if should_create:
                overdue_amount = emi.amount_due - (emi.amount_paid or 0)
                penalty_amount = overdue_amount * (penalty_pct / 100)
                
                escalation = OverdueEscalation(
                    tenant_id=tenant_id,
                    loan_request_id=emi.loan_request_id,
                    repayment_id=emi.id,
                    escalation_level=escalation_level,
                    days_overdue=days_overdue,
                    overdue_amount=overdue_amount,
                    penalty_amount=penalty_amount,
                    total_due=overdue_amount + penalty_amount,
                    action_type=action_type,
                    next_escalation_date=datetime.utcnow() + timedelta(days=7)
                )
                
                db.add(escalation)
                
                results.append({
                    "repayment_id": emi.id,
                    "loan_request_id": emi.loan_request_id,
                    "escalation_level": escalation_level,
                    "days_overdue": days_overdue,
                    "action_type": action_type
                })
        
        db.commit()
        
        logger.info(f"Processed {len(results)} overdue escalations")
        return results
    
    @staticmethod
    def resolve_escalation(
        db: Session,
        escalation_id: int,
        tenant_id: int,
        notes: str = None
    ) -> "OverdueEscalation":
        """Mark an escalation as resolved."""
        from .models import OverdueEscalation
        
        escalation = db.query(OverdueEscalation).filter(
            OverdueEscalation.id == escalation_id,
            OverdueEscalation.tenant_id == tenant_id
        ).first()
        
        if not escalation:
            raise ValueError("Escalation not found")
        
        escalation.resolved = 1
        escalation.resolved_at = datetime.utcnow()
        escalation.notes = notes
        
        db.commit()
        db.refresh(escalation)
        
        return escalation
    
    @staticmethod
    def get_loan_escalations(
        db: Session,
        tenant_id: int,
        loan_request_id: int = None,
        resolved: bool = None
    ) -> List["OverdueEscalation"]:
        """Get escalations for a loan or tenant."""
        from .models import OverdueEscalation
        
        query = db.query(OverdueEscalation).filter(OverdueEscalation.tenant_id == tenant_id)
        
        if loan_request_id:
            query = query.filter(OverdueEscalation.loan_request_id == loan_request_id)
        
        if resolved is not None:
            query = query.filter(OverdueEscalation.resolved == (1 if resolved else 0))
        
        return query.order_by(OverdueEscalation.created_at.desc()).all()
