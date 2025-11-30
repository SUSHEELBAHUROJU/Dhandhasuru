"""
Dhandhasuru Credit Guarantee Platform
=====================================

A microservice-ready modular monolith for B2B credit guarantees.

This application is structured as separate service modules that can later be
extracted into independent microservices. Communication between services
happens through an in-memory event bus that can be replaced with Kafka.

Services:
- Auth Service: JWT authentication, RBAC, user management
- KYC Service: Retailer onboarding, PAN/GST validation
- Credit Scoring Service: Rule-based scoring, credit limit assignment
- Invoice Service: Invoice creation, POD upload, due-date tracking
- Guarantee Engine: Exposure reservation, guarantee activation
- Fintech Connector: NBFC loan requests, EMI schedules
- Payments Service: Payment gateway integration (mock)
- Ledger Service: Append-only immutable event log
- Notifications Service: SMS/email notifications (mock)
- Admin Service: KPIs, manual overrides, audit logs
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import logging
import os

from core.config import settings
from core.database import Base, engine, init_db
from core.logging_config import setup_logging, get_logger
from core.event_bus import event_bus

from services.auth_service.router import router as auth_router, tenants_router, invitations_router, audit_router
from services.kyc_service.router import router as kyc_router
from services.credit_scoring_service.router import router as credit_router
from services.invoice_service.router import router as invoice_router
from services.guarantee_engine.router import router as guarantee_router
from services.fintech_connector.router import router as fintech_router, partner_router as fintech_partner_router, webhook_router as fintech_webhook_router, co_lender_router
from services.payments_service.router import router as payments_router
from services.ledger_service.router import (
    router as ledger_router,
    accounts_router, journals_router, aging_router,
    tax_router, sequence_router, sync_router
)
from services.notifications_service.router import router as notifications_router
from services.admin_service.router import router as admin_router

from services.auth_service.models import User, Tenant, Invitation, OTPToken, AuditLog as AuthAuditLog, RefreshToken
from services.kyc_service.models import Retailer, Supplier, FintechPartner
from services.credit_scoring_service.models import CreditLimit, CreditScoreHistory
from services.invoice_service.models import Invoice, InvoicePayment, InvoiceStatusHistory
from services.guarantee_engine.models import Exposure, GuaranteeEvent, RetailerBlock, SupplierBlock
from services.fintech_connector.models import (
    LoanRequest, LoanRepayment, FintechWebhookLog,
    FintechPartnerConfig, PartnerRateLimit, PartnerAPILog
)
from services.payments_service.models import Payment
from services.ledger_service.models import (
    LedgerEntry, Account, Journal, JournalEntry,
    PartyBalance, TaxComponent, InvoiceNumberSequence, SyncQueue
)
from services.notifications_service.models import Notification
from services.admin_service.models import AuditLog

from services.ledger_service.service import setup_ledger_event_handlers

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging("INFO")
    logger.info("Starting Dhandhasuru Credit Guarantee Platform...")
    
    logger.info("Initializing database...")
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created successfully")
    
    logger.info("Setting up event handlers...")
    setup_ledger_event_handlers(None)
    logger.info("Event handlers registered")
    
    logger.info(f"Application started: {settings.PROJECT_NAME} v{settings.VERSION}")
    
    yield
    
    logger.info("Shutting down application...")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="""
    Dhandhasuru Credit Guarantee Platform API
    
    A B2B credit-guarantee platform where suppliers can sell inventory on credit
    to retailers while the platform guarantees payment to suppliers.
    
    ## Features
    
    - **Retailer Onboarding & KYC**: Multi-step onboarding with PAN/GST validation
    - **Credit Scoring**: Rule-based credit assessment and limit assignment
    - **Invoice Management**: Create invoices with platform credit payment mode
    - **Guarantee Engine**: Reserve exposures and activate guarantees on default
    - **Fintech Integration**: Loan conversion for defaulted invoices
    - **Payments**: Process payments and payouts (mock gateway)
    - **Ledger**: Immutable audit trail for all financial events
    - **Notifications**: SMS/Email reminders (mock)
    - **Admin Dashboard**: KPIs, reconciliation, manual overrides
    
    ## User Roles
    
    - **Retailer**: Onboard, view credit, pay invoices
    - **Supplier**: Create invoices, upload POD, view exposures
    - **Fintech**: Approve/decline loans, manage EMI schedules
    - **Admin**: Full platform access, KPIs, overrides
    """,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal error occurred. Please try again later."}
    )


app.include_router(auth_router, prefix=settings.API_PREFIX)
app.include_router(tenants_router, prefix=settings.API_PREFIX)
app.include_router(invitations_router, prefix=settings.API_PREFIX)
app.include_router(audit_router, prefix=settings.API_PREFIX)
app.include_router(kyc_router, prefix=settings.API_PREFIX)
app.include_router(credit_router, prefix=settings.API_PREFIX)
app.include_router(invoice_router, prefix=settings.API_PREFIX)
app.include_router(guarantee_router, prefix=settings.API_PREFIX)
app.include_router(fintech_router, prefix=settings.API_PREFIX)
app.include_router(fintech_partner_router, prefix=settings.API_PREFIX)
app.include_router(fintech_webhook_router, prefix=settings.API_PREFIX)
app.include_router(co_lender_router, prefix=settings.API_PREFIX)
app.include_router(payments_router, prefix=settings.API_PREFIX)
app.include_router(ledger_router, prefix=settings.API_PREFIX)
app.include_router(accounts_router, prefix=settings.API_PREFIX)
app.include_router(journals_router, prefix=settings.API_PREFIX)
app.include_router(aging_router, prefix=settings.API_PREFIX)
app.include_router(tax_router, prefix=settings.API_PREFIX)
app.include_router(sequence_router, prefix=settings.API_PREFIX)
app.include_router(sync_router, prefix=settings.API_PREFIX)
app.include_router(notifications_router, prefix=settings.API_PREFIX)
app.include_router(admin_router, prefix=settings.API_PREFIX)


@app.get("/api/info")
async def api_info():
    """API information endpoint."""
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "description": "B2B Credit Guarantee Platform for Indian Retailers",
        "docs": "/docs",
        "redoc": "/redoc",
        "api_prefix": settings.API_PREFIX,
        "endpoints": {
            "auth": f"{settings.API_PREFIX}/auth",
            "kyc": f"{settings.API_PREFIX}/kyc",
            "credit": f"{settings.API_PREFIX}/credit",
            "invoices": f"{settings.API_PREFIX}/invoices",
            "guarantee": f"{settings.API_PREFIX}/guarantee",
            "loans": f"{settings.API_PREFIX}/loans",
            "payments": f"{settings.API_PREFIX}/payments",
            "ledger": f"{settings.API_PREFIX}/ledger",
            "notifications": f"{settings.API_PREFIX}/notifications",
            "admin": f"{settings.API_PREFIX}/admin"
        }
    }


@app.get("/health")
async def health_check():
    """Basic health check endpoint."""
    return {
        "status": "healthy",
        "version": settings.VERSION,
        "database": "connected"
    }


@app.get("/health/detailed")
async def detailed_health_check():
    """Detailed health check with dependency status."""
    from sqlalchemy import text
    from core.database import SessionLocal
    from datetime import datetime
    
    health_status = {
        "status": "healthy",
        "version": settings.VERSION,
        "timestamp": datetime.utcnow().isoformat(),
        "checks": {}
    }
    
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        health_status["checks"]["database"] = {"status": "healthy", "message": "Connected"}
    except Exception as e:
        health_status["checks"]["database"] = {"status": "unhealthy", "message": str(e)}
        health_status["status"] = "unhealthy"
    
    health_status["checks"]["event_bus"] = {
        "status": "healthy",
        "subscribers": len(event_bus.get_subscribers()),
        "message": "In-memory event bus active"
    }
    
    return health_status


@app.post("/api/v1/scheduler/run-overdue-check")
async def run_overdue_check(tenant_id: int = None):
    """Manually trigger overdue invoice check (for testing or scheduled jobs)."""
    from core.database import SessionLocal
    from services.invoice_service.service import InvoiceService
    
    db = SessionLocal()
    try:
        updated = InvoiceService.check_and_mark_overdue(db, tenant_id)
        return {
            "success": True,
            "invoices_marked_overdue": len(updated),
            "invoice_numbers": [i.invoice_number for i in updated]
        }
    finally:
        db.close()


@app.post("/api/v1/scheduler/run-emi-check")
async def run_emi_overdue_check(tenant_id: int):
    """Manually trigger EMI overdue check and escalation (for testing or scheduled jobs)."""
    from core.database import SessionLocal
    from services.fintech_connector.service import EMIManagementService
    
    db = SessionLocal()
    try:
        results = EMIManagementService.check_overdue_emis(db, tenant_id)
        return {
            "success": True,
            "escalations_created": len(results),
            "details": results
        }
    finally:
        db.close()


@app.post("/api/v1/scheduler/cleanup-tokens")
async def cleanup_expired_tokens():
    """Clean up expired tokens from blacklist."""
    from core.database import SessionLocal
    from services.auth_service.service import TokenBlacklistService
    
    db = SessionLocal()
    try:
        deleted = TokenBlacklistService.cleanup_expired(db)
        return {
            "success": True,
            "tokens_cleaned": deleted
        }
    finally:
        db.close()


@app.get("/events/history")
async def get_event_history(event_name: str = None, limit: int = 100):
    """Get event bus history (for debugging)."""
    return event_bus.get_event_history(event_name, limit)


@app.get("/events/subscribers")
async def get_event_subscribers():
    """Get event subscribers (for debugging)."""
    return event_bus.get_subscribers()


frontend_dist_path = os.path.join(os.path.dirname(__file__), "frontend", "dist")
if os.path.exists(frontend_dist_path):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist_path, "assets")), name="assets")
    
    @app.get("/")
    async def serve_root():
        """Serve the SPA index for root."""
        index_path = os.path.join(frontend_dist_path, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path, media_type="text/html")
        return {"detail": "Frontend not built"}
    
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        """Serve the SPA for any non-API routes."""
        if full_path.startswith("api/") or full_path in ["docs", "redoc", "openapi.json", "health", "events"]:
            return None
        index_path = os.path.join(frontend_dist_path, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path, media_type="text/html")
        return {"detail": "Not found"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)
