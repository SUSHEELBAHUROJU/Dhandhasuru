from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from core.logging_config import get_logger
from services.auth_service.models import User
from services.kyc_service.models import Retailer, Supplier, KYCStatus
from services.credit_scoring_service.models import CreditLimit
from services.invoice_service.models import Invoice, InvoiceStatus
from services.guarantee_engine.models import Exposure, GuaranteeEvent, ExposureStatus, GuaranteeStatus
from services.fintech_connector.models import LoanRequest, LoanStatus
from services.ledger_service.models import LedgerEntry
from .models import AuditLog

logger = get_logger(__name__)


class AdminService:
    """Admin service with multi-tenant isolation."""
    
    @staticmethod
    def get_kpis(db: Session, tenant_id: Optional[int] = None) -> dict:
        """Get platform KPIs for a specific tenant."""
        retailer_query = db.query(Retailer)
        supplier_query = db.query(Supplier)
        invoice_query = db.query(Invoice)
        exposure_query = db.query(Exposure)
        guarantee_query = db.query(GuaranteeEvent)
        loan_query = db.query(LoanRequest)
        
        if tenant_id:
            retailer_query = retailer_query.filter(Retailer.tenant_id == tenant_id)
            supplier_query = supplier_query.filter(Supplier.tenant_id == tenant_id)
            invoice_query = invoice_query.filter(Invoice.tenant_id == tenant_id)
            exposure_query = exposure_query.filter(Exposure.tenant_id == tenant_id)
            guarantee_query = guarantee_query.filter(GuaranteeEvent.tenant_id == tenant_id)
            loan_query = loan_query.filter(LoanRequest.tenant_id == tenant_id)
        
        retailers = retailer_query.all()
        suppliers = supplier_query.all()
        invoices = invoice_query.all()
        exposures = exposure_query.all()
        guarantees = guarantee_query.all()
        loans = loan_query.all()
        
        total_invoices = len(invoices)
        paid_invoices = len([i for i in invoices if i.status == InvoiceStatus.PAID.value])
        defaulted_invoices = len([i for i in invoices if i.status == InvoiceStatus.DEFAULTED.value])
        
        default_rate = (defaulted_invoices / total_invoices * 100) if total_invoices > 0 else 0
        
        active_exposures = [e for e in exposures if e.status == ExposureStatus.RESERVED.value]
        completed_guarantees = [g for g in guarantees if g.status == GuaranteeStatus.PAYOUT_COMPLETED.value]
        
        return {
            "total_retailers": len(retailers),
            "active_retailers": len([r for r in retailers if r.kyc_status == KYCStatus.APPROVED.value]),
            "kyc_approved": len([r for r in retailers if r.kyc_status == KYCStatus.APPROVED.value]),
            "kyc_pending": len([r for r in retailers if r.kyc_status in [KYCStatus.PENDING.value, KYCStatus.DOCUMENTS_SUBMITTED.value]]),
            "total_suppliers": len(suppliers),
            "total_gmv": sum(i.total_amount for i in invoices),
            "total_invoices": total_invoices,
            "active_invoices": len([i for i in invoices if i.status in [InvoiceStatus.PENDING.value, InvoiceStatus.ACTIVE.value]]),
            "paid_invoices": paid_invoices,
            "defaulted_invoices": defaulted_invoices,
            "default_rate": round(default_rate, 2),
            "total_exposures": sum(e.amount_reserved for e in exposures),
            "active_exposures": sum(e.amount_reserved for e in active_exposures),
            "total_guarantees_activated": len(guarantees),
            "total_payout_amount": sum(g.payout_amount for g in completed_guarantees),
            "total_loans": len(loans),
            "active_loans": len([l for l in loans if l.status in [LoanStatus.APPROVED.value, LoanStatus.DISBURSED.value, LoanStatus.ACTIVE.value]])
        }
    
    @staticmethod
    def get_dashboard_stats(db: Session, tenant_id: Optional[int] = None) -> dict:
        """Get dashboard statistics with recent activity for a specific tenant."""
        kpis = AdminService.get_kpis(db, tenant_id=tenant_id)
        
        ledger_query = db.query(LedgerEntry)
        if tenant_id:
            ledger_query = ledger_query.filter(LedgerEntry.tenant_id == tenant_id)
        
        recent_entries = ledger_query.order_by(
            LedgerEntry.created_at.desc()
        ).limit(10).all()
        
        recent_activity = [{
            "id": e.id,
            "event_type": e.event_type,
            "entity_type": e.entity_type,
            "entity_id": e.entity_id,
            "action": e.action,
            "amount": e.amount,
            "created_at": e.created_at.isoformat() if e.created_at else None
        } for e in recent_entries]
        
        alerts = []
        
        overdue_query = db.query(Invoice).filter(
            Invoice.due_date < datetime.utcnow(),
            Invoice.status.in_([InvoiceStatus.PENDING.value, InvoiceStatus.ACTIVE.value])
        )
        if tenant_id:
            overdue_query = overdue_query.filter(Invoice.tenant_id == tenant_id)
        overdue_invoices = overdue_query.count()
        
        if overdue_invoices > 0:
            alerts.append({
                "type": "warning",
                "message": f"{overdue_invoices} invoices are overdue",
                "count": overdue_invoices
            })
        
        kyc_query = db.query(Retailer).filter(
            Retailer.kyc_status == KYCStatus.DOCUMENTS_SUBMITTED.value
        )
        if tenant_id:
            kyc_query = kyc_query.filter(Retailer.tenant_id == tenant_id)
        pending_kyc = kyc_query.count()
        
        if pending_kyc > 0:
            alerts.append({
                "type": "info",
                "message": f"{pending_kyc} KYC applications pending review",
                "count": pending_kyc
            })
        
        loan_query = db.query(LoanRequest).filter(
            LoanRequest.status == LoanStatus.REQUESTED.value
        )
        if tenant_id:
            loan_query = loan_query.filter(LoanRequest.tenant_id == tenant_id)
        pending_loans = loan_query.count()
        
        if pending_loans > 0:
            alerts.append({
                "type": "info",
                "message": f"{pending_loans} loan requests pending approval",
                "count": pending_loans
            })
        
        return {
            "kpis": kpis,
            "recent_activity": recent_activity,
            "alerts": alerts
        }
    
    @staticmethod
    def log_audit(
        db: Session,
        user_id: int,
        action: str,
        entity_type: str = None,
        entity_id: int = None,
        old_value: dict = None,
        new_value: dict = None,
        ip_address: str = None,
        tenant_id: int = None,
        request_id: str = None,
        user_agent: str = None
    ) -> AuditLog:
        """Create an audit log entry."""
        audit = AuditLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            old_values=old_value,
            new_values=new_value,
            ip_address=ip_address,
            request_id=request_id,
            user_agent=user_agent
        )
        db.add(audit)
        db.commit()
        db.refresh(audit)
        
        logger.info(f"Audit logged: {action} by user {user_id} in tenant {tenant_id}")
        return audit
    
    @staticmethod
    def get_audit_logs(
        db: Session,
        tenant_id: Optional[int] = None,
        user_id: int = None,
        action: str = None,
        entity_type: str = None,
        from_date: datetime = None,
        to_date: datetime = None,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[AuditLog], int]:
        """Get audit logs with filters for a specific tenant."""
        query = db.query(AuditLog)
        
        if tenant_id:
            query = query.filter(AuditLog.tenant_id == tenant_id)
        if user_id:
            query = query.filter(AuditLog.user_id == user_id)
        if action:
            query = query.filter(AuditLog.action == action)
        if entity_type:
            query = query.filter(AuditLog.entity_type == entity_type)
        if from_date:
            query = query.filter(AuditLog.created_at >= from_date)
        if to_date:
            query = query.filter(AuditLog.created_at <= to_date)
        
        total = query.count()
        logs = query.order_by(AuditLog.created_at.desc()).offset(skip).limit(limit).all()
        return logs, total
    
    @staticmethod
    def get_reconciliation_data(db: Session, tenant_id: Optional[int] = None) -> dict:
        """Get reconciliation data for a specific tenant."""
        invoice_query = db.query(Invoice)
        exposure_query = db.query(Exposure)
        guarantee_query = db.query(GuaranteeEvent)
        
        if tenant_id:
            invoice_query = invoice_query.filter(Invoice.tenant_id == tenant_id)
            exposure_query = exposure_query.filter(Exposure.tenant_id == tenant_id)
            guarantee_query = guarantee_query.filter(GuaranteeEvent.tenant_id == tenant_id)
        
        invoices = invoice_query.all()
        exposures = exposure_query.all()
        guarantees = guarantee_query.all()
        
        invoice_totals = {
            "total": sum(i.total_amount for i in invoices),
            "paid": sum(i.total_amount for i in invoices if i.status == InvoiceStatus.PAID.value),
            "pending": sum(i.total_amount for i in invoices if i.status in [InvoiceStatus.PENDING.value, InvoiceStatus.ACTIVE.value]),
            "defaulted": sum(i.total_amount for i in invoices if i.status == InvoiceStatus.DEFAULTED.value)
        }
        
        exposure_totals = {
            "total_reserved": sum(e.amount_reserved for e in exposures),
            "active": sum(e.amount_reserved for e in exposures if e.status == ExposureStatus.RESERVED.value),
            "released": sum(e.amount_reserved for e in exposures if e.status == ExposureStatus.RELEASED.value),
            "activated": sum(e.amount_reserved for e in exposures if e.status == ExposureStatus.ACTIVATED.value)
        }
        
        guarantee_totals = {
            "total_payouts": sum(g.payout_amount for g in guarantees),
            "completed_payouts": sum(g.payout_amount for g in guarantees if g.status == GuaranteeStatus.PAYOUT_COMPLETED.value),
            "pending_payouts": sum(g.payout_amount for g in guarantees if g.status in [GuaranteeStatus.ACTIVATED.value, GuaranteeStatus.PAYOUT_INITIATED.value])
        }
        
        return {
            "invoices": invoice_totals,
            "exposures": exposure_totals,
            "guarantees": guarantee_totals,
            "reconciled": abs(invoice_totals["defaulted"] - exposure_totals["activated"]) < 0.01
        }
    
    @staticmethod
    def get_users(
        db: Session,
        tenant_id: Optional[int] = None,
        role: str = None,
        is_active: bool = None,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[User], int]:
        """Get users for a specific tenant."""
        query = db.query(User)
        
        if tenant_id:
            query = query.filter(User.tenant_id == tenant_id)
        if role:
            query = query.filter(User.role == role)
        if is_active is not None:
            query = query.filter(User.is_active == is_active)
        
        total = query.count()
        users = query.order_by(User.created_at.desc()).offset(skip).limit(limit).all()
        return users, total
    
    @staticmethod
    def get_retailers(
        db: Session,
        tenant_id: Optional[int] = None,
        kyc_status: str = None,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[Retailer], int]:
        """Get retailers for a specific tenant."""
        query = db.query(Retailer)
        
        if tenant_id:
            query = query.filter(Retailer.tenant_id == tenant_id)
        if kyc_status:
            query = query.filter(Retailer.kyc_status == kyc_status)
        
        total = query.count()
        retailers = query.order_by(Retailer.id.desc()).offset(skip).limit(limit).all()
        return retailers, total
    
    @staticmethod
    def get_suppliers(
        db: Session,
        tenant_id: Optional[int] = None,
        kyc_status: str = None,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[Supplier], int]:
        """Get suppliers for a specific tenant."""
        query = db.query(Supplier)
        
        if tenant_id:
            query = query.filter(Supplier.tenant_id == tenant_id)
        if kyc_status:
            query = query.filter(Supplier.kyc_status == kyc_status)
        
        total = query.count()
        suppliers = query.order_by(Supplier.id.desc()).offset(skip).limit(limit).all()
        return suppliers, total
    
    @staticmethod
    def activate_user(db: Session, user_id: int, tenant_id: Optional[int] = None) -> User:
        """Activate a user."""
        query = db.query(User).filter(User.id == user_id)
        if tenant_id:
            query = query.filter(User.tenant_id == tenant_id)
        user = query.first()
        if not user:
            raise ValueError("User not found")
        user.is_active = True
        db.commit()
        db.refresh(user)
        return user
    
    @staticmethod
    def deactivate_user(db: Session, user_id: int, tenant_id: Optional[int] = None) -> User:
        """Deactivate a user."""
        query = db.query(User).filter(User.id == user_id)
        if tenant_id:
            query = query.filter(User.tenant_id == tenant_id)
        user = query.first()
        if not user:
            raise ValueError("User not found")
        user.is_active = False
        db.commit()
        db.refresh(user)
        return user
