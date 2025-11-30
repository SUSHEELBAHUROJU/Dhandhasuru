"""
End-to-End Demo Flow Script
===========================

Simulates a complete credit guarantee flow:
1. Retailer onboards and gets KYC approved
2. Supplier creates an invoice on credit
3. Platform issues payment guarantee
4. Retailer defaults on payment
5. Platform triggers guarantee payout to supplier
6. Fintech partner converts debt to loan
7. Retailer repays through EMIs

Run with: python scripts/demo_flow.py
"""

import sys
import os
import time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timedelta
from core.database import SessionLocal, engine, Base
from core.security import get_password_hash
from core.event_bus import event_bus

from services.auth_service.models import User
from services.kyc_service.models import Retailer, Supplier
from services.credit_scoring_service.models import CreditLimit
from services.invoice_service.models import Invoice
from services.guarantee_engine.models import Exposure, GuaranteeEvent
from services.fintech_connector.models import LoanRequest
from services.payments_service.models import Payment
from services.ledger_service.models import LedgerEntry


def step(number, title):
    """Print step header."""
    print()
    print(f"{'='*60}")
    print(f"STEP {number}: {title}")
    print(f"{'='*60}")
    time.sleep(0.5)


def substep(text):
    """Print substep."""
    print(f"  -> {text}")
    time.sleep(0.3)


def success(text):
    """Print success message."""
    print(f"  [OK] {text}")


def run_demo_flow():
    """Execute the complete demo flow."""
    print()
    print("*" * 60)
    print("  DHANDHASURU CREDIT GUARANTEE PLATFORM")
    print("  End-to-End Demo Flow")
    print("*" * 60)
    print()
    print("This script demonstrates the complete credit guarantee")
    print("lifecycle from retailer onboarding to loan repayment.")
    print()
    
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    try:
        step(1, "RETAILER ONBOARDING")
        
        substep("Creating new retailer user...")
        demo_email = f"demo_retailer_{int(time.time())}@test.com"
        retailer_user = User(
            email=demo_email,
            password_hash=get_password_hash("demo123"),
            role="retailer",
            is_active=True,
        )
        db.add(retailer_user)
        db.commit()
        db.refresh(retailer_user)
        success(f"Retailer registered: {demo_email}")
        
        substep("Submitting KYC documents...")
        retailer = Retailer(
            user_id=retailer_user.id,
            business_name="Demo Electronics Store",
            pan_number="DEMOP1234E",
            gst_number="27DEMOP1234E1Z5",
            business_address="Shop 15, Main Market, Delhi",
            bank_account_number="1234567890",
            bank_ifsc="HDFC0001234",
            kyc_status="pending",
        )
        db.add(retailer)
        db.commit()
        success("KYC documents submitted")
        
        substep("Admin approves KYC...")
        retailer.kyc_status = "approved"
        retailer.kyc_verified_at = datetime.utcnow()
        db.commit()
        success("KYC approved!")
        
        event_bus.publish("kyc.approved", {
            "user_id": retailer_user.id,
            "retailer_id": retailer.id
        })
        
        step(2, "CREDIT ASSESSMENT")
        
        substep("Calculating credit score based on business profile...")
        credit_score = 720
        credit_limit_amount = 200000.0
        
        credit_limit = CreditLimit(
            user_id=retailer_user.id,
            total_limit=credit_limit_amount,
            available_limit=credit_limit_amount,
            utilized_limit=0,
            score=credit_score,
            status="active",
        )
        db.add(credit_limit)
        db.commit()
        success(f"Credit score: {credit_score}")
        success(f"Credit limit approved: Rs. {credit_limit_amount:,.0f}")
        
        event_bus.publish("credit.limit_assigned", {
            "user_id": retailer_user.id,
            "limit": credit_limit_amount
        })
        
        step(3, "SUPPLIER CREATES INVOICE")
        
        substep("Looking up supplier account...")
        supplier_user = db.query(User).filter(User.email == "supplier@demo.com").first()
        if not supplier_user:
            supplier_user = User(
                email="supplier@demo.com",
                password_hash=get_password_hash("demo123"),
                role="supplier",
                is_active=True,
            )
            db.add(supplier_user)
            db.commit()
            db.refresh(supplier_user)
        
        substep("Creating credit invoice for goods sold...")
        invoice_amount = 75000.0
        invoice = Invoice(
            retailer_id=retailer_user.id,
            supplier_id=supplier_user.id,
            invoice_number=f"INV-DEMO-{int(time.time())}",
            total_amount=invoice_amount,
            status="active",
            due_date=datetime.utcnow() + timedelta(days=30),
            items_description="Electronics goods - TVs, Phones, Accessories",
        )
        db.add(invoice)
        db.commit()
        db.refresh(invoice)
        success(f"Invoice created: {invoice.invoice_number}")
        success(f"Amount: Rs. {invoice_amount:,.0f}")
        success(f"Due date: {invoice.due_date.strftime('%d %b %Y')}")
        
        substep("Updating retailer's credit utilization...")
        credit_limit.utilized_limit += invoice_amount
        credit_limit.available_limit -= invoice_amount
        db.commit()
        success(f"Available credit: Rs. {credit_limit.available_limit:,.0f}")
        
        step(4, "PLATFORM ISSUES GUARANTEE")
        
        substep("Creating exposure record...")
        exposure = Exposure(
            invoice_id=invoice.id,
            retailer_id=retailer_user.id,
            supplier_id=supplier_user.id,
            exposure_amount=invoice_amount,
            status="reserved",
        )
        db.add(exposure)
        db.commit()
        success(f"Exposure reserved: Rs. {invoice_amount:,.0f}")
        
        substep("Activating payment guarantee...")
        guarantee = GuaranteeEvent(
            exposure_id=exposure.id,
            invoice_id=invoice.id,
            event_type="guarantee_activated",
            amount=invoice_amount,
            status="active",
        )
        db.add(guarantee)
        exposure.status = "guaranteed"
        db.commit()
        success("Payment guarantee activated!")
        success("Supplier is now protected against default")
        
        event_bus.publish("guarantee.activated", {
            "invoice_id": invoice.id,
            "amount": invoice_amount
        })
        
        step(5, "RETAILER DEFAULTS ON PAYMENT")
        
        substep("Simulating payment due date passing...")
        invoice.due_date = datetime.utcnow() - timedelta(days=5)
        invoice.status = "overdue"
        db.commit()
        success("Invoice is now overdue!")
        
        substep("Grace period expires - triggering default...")
        invoice.status = "defaulted"
        exposure.status = "default_triggered"
        db.commit()
        success("DEFAULT TRIGGERED!")
        
        event_bus.publish("invoice.defaulted", {
            "invoice_id": invoice.id,
            "retailer_id": retailer_user.id,
            "amount": invoice_amount
        })
        
        step(6, "PLATFORM PAYS OUT TO SUPPLIER")
        
        substep("Processing guarantee payout...")
        payout = Payment(
            invoice_id=invoice.id,
            amount=invoice_amount,
            payment_type="payout",
            payment_method="platform_guarantee",
            status="completed",
            payer_id=None,
            payee_id=supplier_user.id,
        )
        db.add(payout)
        
        payout_event = GuaranteeEvent(
            exposure_id=exposure.id,
            invoice_id=invoice.id,
            event_type="payout_completed",
            amount=invoice_amount,
            status="completed",
        )
        db.add(payout_event)
        exposure.status = "paid_out"
        db.commit()
        
        success(f"Payout completed: Rs. {invoice_amount:,.0f}")
        success("Supplier has received guaranteed payment!")
        
        event_bus.publish("guarantee.payout_completed", {
            "invoice_id": invoice.id,
            "supplier_id": supplier_user.id,
            "amount": invoice_amount
        })
        
        step(7, "DEBT CONVERTS TO LOAN")
        
        substep("Initiating loan conversion with NBFC partner...")
        interest_rate = 18.0
        tenure_months = 6
        emi_amount = invoice_amount * (1 + interest_rate/100) / tenure_months
        
        loan = LoanRequest(
            invoice_id=invoice.id,
            retailer_id=retailer_user.id,
            principal_amount=invoice_amount,
            interest_rate=interest_rate,
            tenure_months=tenure_months,
            emi_amount=round(emi_amount, 2),
            status="pending",
        )
        db.add(loan)
        db.commit()
        db.refresh(loan)
        success("Loan request created")
        
        substep("NBFC partner approves loan...")
        loan.status = "active"
        loan.approved_at = datetime.utcnow()
        db.commit()
        success(f"Loan approved!")
        success(f"Principal: Rs. {invoice_amount:,.0f}")
        success(f"Interest rate: {interest_rate}% p.a.")
        success(f"EMI: Rs. {emi_amount:,.0f} x {tenure_months} months")
        
        event_bus.publish("loan.approved", {
            "loan_id": loan.id,
            "retailer_id": retailer_user.id,
            "amount": invoice_amount
        })
        
        step(8, "RETAILER REPAYS LOAN")
        
        substep("Processing first EMI payment...")
        repayment1 = Payment(
            invoice_id=invoice.id,
            amount=emi_amount,
            payment_type="loan_repayment",
            payment_method="bank_transfer",
            status="completed",
            payer_id=retailer_user.id,
        )
        db.add(repayment1)
        db.commit()
        success(f"EMI 1 paid: Rs. {emi_amount:,.0f}")
        
        substep("Processing remaining EMI payments...")
        for i in range(2, tenure_months + 1):
            repayment = Payment(
                invoice_id=invoice.id,
                amount=emi_amount,
                payment_type="loan_repayment",
                payment_method="bank_transfer",
                status="completed",
                payer_id=retailer_user.id,
            )
            db.add(repayment)
        db.commit()
        success(f"All {tenure_months} EMIs paid!")
        
        substep("Closing loan...")
        loan.status = "completed"
        db.commit()
        success("Loan fully repaid and closed!")
        
        event_bus.publish("loan.completed", {
            "loan_id": loan.id,
            "retailer_id": retailer_user.id
        })
        
        print()
        print("*" * 60)
        print("  DEMO FLOW COMPLETED SUCCESSFULLY!")
        print("*" * 60)
        print()
        print("Summary:")
        print("-" * 40)
        print(f"  Retailer: {demo_email}")
        print(f"  Invoice: {invoice.invoice_number}")
        print(f"  Amount: Rs. {invoice_amount:,.0f}")
        print(f"  Outcome: Default -> Guarantee Payout -> Loan Repaid")
        print()
        print("The platform successfully:")
        print("  1. Protected the supplier from payment default")
        print("  2. Converted the debt to a structured loan")
        print("  3. Recovered the amount through EMI payments")
        print()
        
    finally:
        db.close()


if __name__ == "__main__":
    run_demo_flow()
