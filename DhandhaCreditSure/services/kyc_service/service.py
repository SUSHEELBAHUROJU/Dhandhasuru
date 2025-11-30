from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional, List
from core.event_bus import event_bus, EventTopics
from core.logging_config import get_logger
from .models import Retailer, Supplier, FintechPartner, KYCStatus
from .schemas import RetailerOnboard, RetailerKYCSubmit, RetailerUpdate, SupplierOnboard

logger = get_logger(__name__)


class KYCService:
    
    @staticmethod
    def create_retailer(db: Session, user_id: int, data: RetailerOnboard) -> Retailer:
        """Create a new retailer profile."""
        existing = db.query(Retailer).filter(Retailer.user_id == user_id).first()
        if existing:
            raise ValueError("Retailer profile already exists for this user")
        
        retailer = Retailer(
            user_id=user_id,
            business_name=data.business_name,
            pan=data.pan,
            gst=data.gst,
            address=data.address,
            city=data.city,
            state=data.state,
            pincode=data.pincode,
            kyc_status=KYCStatus.PENDING.value
        )
        db.add(retailer)
        db.commit()
        db.refresh(retailer)
        
        logger.info(f"Retailer profile created: {retailer.id} for user {user_id}")
        return retailer
    
    @staticmethod
    def submit_kyc(db: Session, retailer_id: int, data: RetailerKYCSubmit) -> Retailer:
        """Submit KYC documents for verification."""
        retailer = db.query(Retailer).filter(Retailer.id == retailer_id).first()
        if not retailer:
            raise ValueError("Retailer not found")
        
        if retailer.kyc_status == KYCStatus.APPROVED.value:
            raise ValueError("KYC already approved")
        
        retailer.pan = data.pan
        retailer.gst = data.gst
        retailer.bank_account_number = data.bank_account_number
        retailer.bank_ifsc = data.bank_ifsc
        retailer.bank_name = data.bank_name
        retailer.kyc_documents = data.documents or {}
        retailer.kyc_status = KYCStatus.DOCUMENTS_SUBMITTED.value
        
        db.commit()
        db.refresh(retailer)
        
        event_bus.publish(EventTopics.KYC_SUBMITTED, {
            "retailer_id": retailer.id,
            "user_id": retailer.user_id,
            "pan": retailer.pan,
            "gst": retailer.gst
        })
        
        logger.info(f"KYC submitted for retailer: {retailer_id}")
        return retailer
    
    @staticmethod
    def approve_kyc(db: Session, retailer_id: int) -> Retailer:
        """Approve KYC for a retailer (admin action)."""
        retailer = db.query(Retailer).filter(Retailer.id == retailer_id).first()
        if not retailer:
            raise ValueError("Retailer not found")
        
        retailer.kyc_status = KYCStatus.APPROVED.value
        retailer.kyc_verified_at = datetime.utcnow()
        retailer.kyc_rejection_reason = None
        
        db.commit()
        db.refresh(retailer)
        
        event_bus.publish(EventTopics.KYC_COMPLETED, {
            "retailer_id": retailer.id,
            "user_id": retailer.user_id,
            "status": "approved"
        })
        
        logger.info(f"KYC approved for retailer: {retailer_id}")
        return retailer
    
    @staticmethod
    def reject_kyc(db: Session, retailer_id: int, reason: str) -> Retailer:
        """Reject KYC for a retailer (admin action)."""
        retailer = db.query(Retailer).filter(Retailer.id == retailer_id).first()
        if not retailer:
            raise ValueError("Retailer not found")
        
        retailer.kyc_status = KYCStatus.REJECTED.value
        retailer.kyc_rejection_reason = reason
        
        db.commit()
        db.refresh(retailer)
        
        event_bus.publish(EventTopics.KYC_COMPLETED, {
            "retailer_id": retailer.id,
            "user_id": retailer.user_id,
            "status": "rejected",
            "reason": reason
        })
        
        logger.info(f"KYC rejected for retailer: {retailer_id}")
        return retailer
    
    @staticmethod
    def get_retailer(db: Session, retailer_id: int) -> Optional[Retailer]:
        """Get retailer by ID."""
        return db.query(Retailer).filter(Retailer.id == retailer_id).first()
    
    @staticmethod
    def get_retailer_by_user(db: Session, user_id: int) -> Optional[Retailer]:
        """Get retailer by user ID."""
        return db.query(Retailer).filter(Retailer.user_id == user_id).first()
    
    @staticmethod
    def get_retailers(db: Session, kyc_status: str = None, skip: int = 0, limit: int = 100) -> List[Retailer]:
        """Get all retailers with optional status filter."""
        query = db.query(Retailer)
        if kyc_status:
            query = query.filter(Retailer.kyc_status == kyc_status)
        return query.offset(skip).limit(limit).all()
    
    @staticmethod
    def create_supplier(db: Session, user_id: int, data: SupplierOnboard) -> Supplier:
        """Create a new supplier profile."""
        existing = db.query(Supplier).filter(Supplier.user_id == user_id).first()
        if existing:
            raise ValueError("Supplier profile already exists for this user")
        
        supplier = Supplier(
            user_id=user_id,
            business_name=data.business_name,
            gst=data.gst,
            pan=data.pan,
            bank_account_number=data.bank_account_number,
            bank_ifsc=data.bank_ifsc,
            bank_name=data.bank_name,
            address=data.address,
            city=data.city,
            state=data.state,
            pincode=data.pincode
        )
        db.add(supplier)
        db.commit()
        db.refresh(supplier)
        
        logger.info(f"Supplier profile created: {supplier.id} for user {user_id}")
        return supplier
    
    @staticmethod
    def get_supplier(db: Session, supplier_id: int) -> Optional[Supplier]:
        """Get supplier by ID."""
        return db.query(Supplier).filter(Supplier.id == supplier_id).first()
    
    @staticmethod
    def get_supplier_by_user(db: Session, user_id: int) -> Optional[Supplier]:
        """Get supplier by user ID."""
        return db.query(Supplier).filter(Supplier.user_id == user_id).first()
    
    @staticmethod
    def get_suppliers(db: Session, skip: int = 0, limit: int = 100) -> List[Supplier]:
        """Get all suppliers."""
        return db.query(Supplier).offset(skip).limit(limit).all()
    
    @staticmethod
    def get_fintech_partner_by_user(db: Session, user_id: int) -> Optional[FintechPartner]:
        """Get fintech partner by user ID."""
        return db.query(FintechPartner).filter(FintechPartner.user_id == user_id).first()
