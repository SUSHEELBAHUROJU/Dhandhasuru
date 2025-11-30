"""
Seed Demo Data Script
=====================

Creates demo users and sample data for testing the Dhandhasuru platform.

Run with: python scripts/seed_demo_data.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timedelta
from core.database import SessionLocal, engine, Base
from core.security import get_password_hash
from services.auth_service.models import User
from services.kyc_service.models import Retailer, Supplier, FintechPartner
from services.credit_scoring_service.models import CreditLimit
from services.invoice_service.models import Invoice
from services.guarantee_engine.models import Exposure, GuaranteeEvent


def create_demo_users(db):
    """Create demo users for each role."""
    demo_users = [
        {
            "email": "retailer@demo.com",
            "password": "demo123",
            "role": "retailer",
            "is_active": True,
        },
        {
            "email": "supplier@demo.com",
            "password": "demo123",
            "role": "supplier",
            "is_active": True,
        },
        {
            "email": "fintech@demo.com",
            "password": "demo123",
            "role": "fintech",
            "is_active": True,
        },
        {
            "email": "admin@demo.com",
            "password": "demo123",
            "role": "admin",
            "is_active": True,
        },
    ]
    
    created_users = {}
    for user_data in demo_users:
        existing = db.query(User).filter(User.email == user_data["email"]).first()
        if existing:
            print(f"User {user_data['email']} already exists, skipping...")
            created_users[user_data["role"]] = existing
            continue
            
        user = User(
            email=user_data["email"],
            password_hash=get_password_hash(user_data["password"]),
            role=user_data["role"],
            is_active=user_data["is_active"],
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        created_users[user_data["role"]] = user
        print(f"Created user: {user_data['email']} ({user_data['role']})")
    
    return created_users


def create_demo_retailers(db, retailer_user):
    """Create demo retailer profile with KYC."""
    existing = db.query(Retailer).filter(Retailer.user_id == retailer_user.id).first()
    if existing:
        print("Retailer profile already exists, skipping...")
        return existing
    
    retailer = Retailer(
        user_id=retailer_user.id,
        business_name="Demo Retail Store",
        pan="ABCDE1234F",
        gst="22ABCDE1234F1Z5",
        address="123 Market Street, Mumbai, Maharashtra 400001",
        city="Mumbai",
        state="Maharashtra",
        pincode="400001",
        bank_account_number="1234567890123456",
        bank_ifsc="SBIN0001234",
        bank_name="State Bank of India",
        kyc_status="approved",
        kyc_verified_at=datetime.utcnow(),
    )
    db.add(retailer)
    db.commit()
    db.refresh(retailer)
    print(f"Created retailer profile for user {retailer_user.email}")
    return retailer


def create_demo_suppliers(db, supplier_user):
    """Create demo supplier profile."""
    existing = db.query(Supplier).filter(Supplier.user_id == supplier_user.id).first()
    if existing:
        print("Supplier profile already exists, skipping...")
        return existing
    
    supplier = Supplier(
        user_id=supplier_user.id,
        business_name="Demo Wholesale Suppliers",
        pan="XYZAB9876C",
        gst="27XYZAB9876C1Z1",
        address="456 Industrial Area, Pune, Maharashtra 411001",
        city="Pune",
        state="Maharashtra",
        pincode="411001",
        bank_account_number="9876543210123456",
        bank_ifsc="HDFC0001234",
        bank_name="HDFC Bank",
        is_verified=1,
    )
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    print(f"Created supplier profile for user {supplier_user.email}")
    return supplier


def create_demo_fintech(db, fintech_user):
    """Create demo fintech partner profile."""
    existing = db.query(FintechPartner).filter(FintechPartner.user_id == fintech_user.id).first()
    if existing:
        print("Fintech partner already exists, skipping...")
        return existing
    
    partner = FintechPartner(
        user_id=fintech_user.id,
        company_name="Demo NBFC Partners",
        nbfc_license="NBFC-123456",
        is_active=1,
    )
    db.add(partner)
    db.commit()
    db.refresh(partner)
    print(f"Created fintech partner for user {fintech_user.email}")
    return partner


def create_demo_credit_limits(db, retailer):
    """Create demo credit limit for retailer."""
    existing = db.query(CreditLimit).filter(CreditLimit.retailer_id == retailer.id).first()
    if existing:
        print("Credit limit already exists, skipping...")
        return existing
    
    credit_limit = CreditLimit(
        retailer_id=retailer.id,
        limit_total=500000.0,
        limit_available=450000.0,
        limit_utilized=50000.0,
        credit_score=720,
        status="active",
    )
    db.add(credit_limit)
    db.commit()
    db.refresh(credit_limit)
    print(f"Created credit limit for retailer: Rs. 500,000")
    return credit_limit


def create_demo_invoices(db, retailer, supplier):
    """Create demo invoices."""
    invoices_data = [
        {
            "invoice_number": "INV-2024-001",
            "amount": 45000.0,
            "total_amount": 50000.0,
            "status": "active",
            "due_date": datetime.utcnow() + timedelta(days=30),
        },
        {
            "invoice_number": "INV-2024-002",
            "amount": 68000.0,
            "total_amount": 75000.0,
            "status": "overdue",
            "due_date": datetime.utcnow() - timedelta(days=5),
        },
        {
            "invoice_number": "INV-2024-003",
            "amount": 22500.0,
            "total_amount": 25000.0,
            "status": "paid",
            "due_date": datetime.utcnow() - timedelta(days=10),
        },
    ]
    
    created_invoices = []
    for inv_data in invoices_data:
        existing = db.query(Invoice).filter(Invoice.invoice_number == inv_data["invoice_number"]).first()
        if existing:
            print(f"Invoice {inv_data['invoice_number']} already exists, skipping...")
            created_invoices.append(existing)
            continue
        
        invoice = Invoice(
            retailer_id=retailer.id,
            supplier_id=supplier.id,
            invoice_number=inv_data["invoice_number"],
            amount=inv_data["amount"],
            total_amount=inv_data["total_amount"],
            status=inv_data["status"],
            due_date=inv_data["due_date"],
            description="Sample goods for demo",
        )
        db.add(invoice)
        db.commit()
        db.refresh(invoice)
        created_invoices.append(invoice)
        print(f"Created invoice: {inv_data['invoice_number']} - Rs. {inv_data['total_amount']}")
    
    return created_invoices


def main():
    """Seed all demo data."""
    print("=" * 60)
    print("Dhandhasuru Demo Data Seeder")
    print("=" * 60)
    print()
    
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    try:
        print("Creating demo users...")
        print("-" * 40)
        users = create_demo_users(db)
        print()
        
        print("Creating retailer profile...")
        print("-" * 40)
        retailer = create_demo_retailers(db, users["retailer"])
        print()
        
        print("Creating supplier profile...")
        print("-" * 40)
        supplier = create_demo_suppliers(db, users["supplier"])
        print()
        
        print("Creating fintech partner...")
        print("-" * 40)
        fintech = create_demo_fintech(db, users["fintech"])
        print()
        
        print("Creating credit limits...")
        print("-" * 40)
        credit = create_demo_credit_limits(db, retailer)
        print()
        
        print("Creating sample invoices...")
        print("-" * 40)
        invoices = create_demo_invoices(db, retailer, supplier)
        print()
        
        print("=" * 60)
        print("Demo data seeding complete!")
        print("=" * 60)
        print()
        print("Demo Accounts (password: demo123):")
        print("-" * 40)
        print("Retailer:  retailer@demo.com")
        print("Supplier:  supplier@demo.com")
        print("Fintech:   fintech@demo.com")
        print("Admin:     admin@demo.com")
        print()
        
    finally:
        db.close()


if __name__ == "__main__":
    main()
