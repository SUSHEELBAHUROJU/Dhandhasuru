from fastapi import APIRouter, Depends, HTTPException, status, Header, Request
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from core.database import get_db
from core.security import get_current_user, require_role, RoleChecker
from services.auth_service.models import User
from .schemas import (
    LoanRequestCreate, LoanApproval, LoanDecline,
    LoanRequestResponse, LoanRepaymentResponse, RepaymentRecord, LoanSummary,
    FintechPartnerConfigCreate, FintechPartnerConfigUpdate, FintechPartnerConfigResponse,
    PartnerCredentialsUpdate, PartnerAPILogResponse, EnhancedLoanRequestCreate
)
from .service import FintechConnectorService, PartnerConfigService, RiskMetadataService, WebhookService, CoLendingService, EMIManagementService
from .schemas import (
    LoanRequestCreate, LoanApproval, LoanDecline,
    LoanRequestResponse, LoanRepaymentResponse, RepaymentRecord, LoanSummary,
    FintechPartnerConfigCreate, FintechPartnerConfigUpdate, FintechPartnerConfigResponse,
    PartnerCredentialsUpdate, PartnerAPILogResponse, EnhancedLoanRequestCreate,
    CoLenderCreate, CoLenderUpdate, CoLenderResponse, LoanSplitCreate, LoanSplitResponse,
    CoFinancingArrangement, CoFinancingResponse, RepaymentDistributionResponse,
    LoanRestructuringCreate, LoanRestructuringResponse, PrepaymentCreate, PrepaymentResponse,
    ForeclosureQuoteRequest, ForeclosureQuoteResponse, ForeclosureCreate, ForeclosureResponse,
    OverdueEscalationResponse
)

router = APIRouter(prefix="/loans", tags=["Fintech Connector"])
partner_router = APIRouter(prefix="/partner-configs", tags=["Fintech Partner Configuration"])
webhook_router = APIRouter(prefix="/webhooks/fintech", tags=["Fintech Webhooks"])
co_lender_router = APIRouter(prefix="/co-lenders", tags=["Co-Lending"])


@router.post("/request", response_model=LoanRequestResponse, status_code=status.HTTP_201_CREATED)
async def create_loan_request(
    data: LoanRequestCreate,
    tenant_id: Optional[int] = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a loan conversion request (admin only)."""
    try:
        loan_request = FintechConnectorService.create_loan_request(
            db, 
            data.guarantee_event_id,
            fintech_partner_id=data.fintech_partner_id,
            tenant_id=tenant_id,
            include_risk_metadata=True
        )
        return loan_request
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/request/enhanced", response_model=LoanRequestResponse, status_code=status.HTTP_201_CREATED)
async def create_enhanced_loan_request(
    data: EnhancedLoanRequestCreate,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a loan request with comprehensive risk metadata (admin only)."""
    try:
        loan_request = FintechConnectorService.create_loan_request(
            db, 
            data.guarantee_event_id,
            fintech_partner_id=data.fintech_partner_id,
            tenant_id=tenant_id,
            include_risk_metadata=data.include_risk_metadata
        )
        return loan_request
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{loan_request_id}/risk-metadata")
async def get_loan_risk_metadata(
    loan_request_id: int,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.FINTECH, RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Get or regenerate risk metadata for a loan request."""
    loan = FintechConnectorService.get_loan_request(db, loan_request_id)
    if not loan:
        raise HTTPException(status_code=404, detail="Loan request not found")
    
    if loan.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="Loan request not found")
    
    if loan.risk_metadata:
        return loan.risk_metadata
    
    try:
        risk_metadata = RiskMetadataService.build_risk_metadata(
            db, loan.retailer_id, loan.guarantee_event_id, tenant_id
        )
        loan.risk_metadata = risk_metadata
        db.commit()
        return risk_metadata
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{loan_request_id}/refresh-risk-metadata")
async def refresh_risk_metadata(
    loan_request_id: int,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Refresh risk metadata for a loan request with latest data."""
    loan = FintechConnectorService.get_loan_request(db, loan_request_id)
    if not loan:
        raise HTTPException(status_code=404, detail="Loan request not found")
    
    if loan.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="Loan request not found")
    
    try:
        risk_metadata = RiskMetadataService.build_risk_metadata(
            db, loan.retailer_id, loan.guarantee_event_id, tenant_id
        )
        loan.risk_metadata = risk_metadata
        db.commit()
        return risk_metadata
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{loan_request_id}/approve", response_model=LoanRequestResponse)
async def approve_loan(
    loan_request_id: int,
    data: LoanApproval,
    current_user: User = Depends(require_role([RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Approve a loan request (fintech only)."""
    try:
        loan_request = FintechConnectorService.approve_loan(
            db, loan_request_id, 
            data.interest_rate, 
            data.tenure_months,
            data.external_loan_id,
            current_user.id
        )
        return loan_request
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{loan_request_id}/decline", response_model=LoanRequestResponse)
async def decline_loan(
    loan_request_id: int,
    data: LoanDecline,
    current_user: User = Depends(require_role([RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Decline a loan request (fintech only)."""
    try:
        loan_request = FintechConnectorService.decline_loan(db, loan_request_id, data.reason)
        return loan_request
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{loan_request_id}/disburse", response_model=LoanRequestResponse)
async def mark_disbursed(
    loan_request_id: int,
    current_user: User = Depends(require_role([RoleChecker.FINTECH, RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Mark loan as disbursed (fintech/admin only)."""
    try:
        loan_request = FintechConnectorService.mark_disbursed(db, loan_request_id)
        return loan_request
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/repayment", response_model=LoanRepaymentResponse)
async def record_repayment(
    data: RepaymentRecord,
    current_user: User = Depends(require_role([RoleChecker.FINTECH, RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Record an EMI repayment (fintech/admin only)."""
    try:
        repayment = FintechConnectorService.record_repayment(
            db, data.loan_request_id, data.emi_number, 
            data.amount_paid, data.payment_reference
        )
        return repayment
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=List[LoanRequestResponse])
async def list_loan_requests(
    status: str = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.FINTECH, RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List all loan requests (fintech/admin only)."""
    loans = FintechConnectorService.get_loan_requests(db, status=status, skip=skip, limit=limit)
    return loans


@router.get("/summary", response_model=LoanSummary)
async def get_loan_summary(
    current_user: User = Depends(require_role([RoleChecker.FINTECH, RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get loan summary (fintech/admin only)."""
    summary = FintechConnectorService.get_loan_summary(db)
    return summary


@router.get("/{loan_request_id}", response_model=LoanRequestResponse)
async def get_loan_request(
    loan_request_id: int,
    current_user: User = Depends(require_role([RoleChecker.FINTECH, RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get loan request by ID (fintech/admin only)."""
    loan = FintechConnectorService.get_loan_request(db, loan_request_id)
    if not loan:
        raise HTTPException(status_code=404, detail="Loan request not found")
    return loan


@router.get("/{loan_request_id}/repayments", response_model=List[LoanRepaymentResponse])
async def get_loan_repayments(
    loan_request_id: int,
    current_user: User = Depends(require_role([RoleChecker.FINTECH, RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get repayment schedule for a loan (fintech/admin only)."""
    repayments = FintechConnectorService.get_repayments(db, loan_request_id)
    return repayments


@partner_router.post("", response_model=FintechPartnerConfigResponse, status_code=status.HTTP_201_CREATED)
async def create_partner_config(
    data: FintechPartnerConfigCreate,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a fintech partner configuration (admin only)."""
    try:
        config_data = data.model_dump(exclude={"partner_id"})
        config = PartnerConfigService.create_partner_config(
            db, tenant_id, data.partner_id, config_data, current_user.id
        )
        return config
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@partner_router.get("", response_model=List[FintechPartnerConfigResponse])
async def list_partner_configs(
    tenant_id: int,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List all partner configurations for a tenant (admin only)."""
    try:
        configs = PartnerConfigService.get_partner_configs(db, tenant_id, status, skip, limit)
        return configs
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@partner_router.get("/{config_id}", response_model=FintechPartnerConfigResponse)
async def get_partner_config(
    config_id: int,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get a partner configuration by ID (admin only)."""
    try:
        config = PartnerConfigService.get_partner_config(db, config_id, tenant_id)
        if not config:
            raise HTTPException(status_code=404, detail="Partner configuration not found")
        return config
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@partner_router.put("/{config_id}", response_model=FintechPartnerConfigResponse)
async def update_partner_config(
    config_id: int,
    data: FintechPartnerConfigUpdate,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Update a partner configuration (admin only)."""
    try:
        update_data = data.model_dump(exclude_unset=True)
        config = PartnerConfigService.update_partner_config(db, config_id, tenant_id, update_data)
        return config
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@partner_router.put("/{config_id}/credentials")
async def update_partner_credentials(
    config_id: int,
    data: PartnerCredentialsUpdate,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Update partner API credentials (admin only)."""
    try:
        credentials = data.model_dump(exclude_unset=True)
        PartnerConfigService.update_partner_credentials(db, config_id, tenant_id, credentials)
        return {"message": "Credentials updated successfully"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@partner_router.post("/{config_id}/activate", response_model=FintechPartnerConfigResponse)
async def activate_partner(
    config_id: int,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Activate a partner configuration (admin only)."""
    try:
        config = PartnerConfigService.activate_partner(db, config_id, tenant_id)
        return config
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@partner_router.post("/{config_id}/suspend", response_model=FintechPartnerConfigResponse)
async def suspend_partner(
    config_id: int,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Suspend a partner configuration (admin only)."""
    try:
        config = PartnerConfigService.suspend_partner(db, config_id, tenant_id)
        return config
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@partner_router.post("/{config_id}/set-primary", response_model=FintechPartnerConfigResponse)
async def set_primary_partner(
    config_id: int,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Set a partner as primary for the tenant (admin only)."""
    try:
        config = PartnerConfigService.set_primary_partner(db, config_id, tenant_id)
        return config
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@partner_router.get("/{config_id}/logs", response_model=List[PartnerAPILogResponse])
async def get_partner_api_logs(
    config_id: int,
    tenant_id: int,
    loan_request_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get API logs for a partner (admin only)."""
    try:
        logs = PartnerConfigService.get_api_logs(db, tenant_id, config_id, loan_request_id, skip, limit)
        return logs
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


async def verify_webhook_signature(
    request: Request,
    tenant_id: int,
    partner_id: int,
    db: Session = Depends(get_db)
) -> bool:
    """Verify webhook HMAC signature."""
    body = await request.body()
    signature = request.headers.get("X-Webhook-Signature") or request.headers.get("X-Signature")
    
    config = PartnerConfigService.get_partner_configs(db, tenant_id)
    partner_config = next((c for c in config if c.partner_id == partner_id), None)
    
    if not partner_config or not partner_config.webhook_secret:
        return False
    
    return WebhookService.validate_webhook_signature(
        body, signature, partner_config.webhook_secret
    )


@webhook_router.post("/{tenant_id}/{partner_id}/loan-approved")
async def webhook_loan_approved(
    tenant_id: int,
    partner_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Webhook endpoint for loan approved events from fintech partners."""
    body = await request.body()
    signature = request.headers.get("X-Webhook-Signature") or request.headers.get("X-Signature")
    
    configs = PartnerConfigService.get_partner_configs(db, tenant_id)
    partner_config = next((c for c in configs if c.partner_id == partner_id), None)
    
    if partner_config and partner_config.webhook_secret:
        if not WebhookService.validate_webhook_signature(body, signature, partner_config.webhook_secret):
            WebhookService.log_webhook(db, tenant_id, partner_id, "loan_approved", {}, False, "Invalid signature")
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
    
    try:
        import json
        payload = json.loads(body)
        
        loan = WebhookService.process_loan_approved(
            db, tenant_id,
            external_loan_id=payload.get("external_loan_id"),
            interest_rate=payload.get("interest_rate"),
            tenure_months=payload.get("tenure_months"),
            emi_amount=payload.get("emi_amount"),
            processing_fee=payload.get("processing_fee", 0.0),
            remarks=payload.get("remarks")
        )
        
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_approved", payload, True)
        
        return {"success": True, "message": "Loan approved processed", "loan_id": loan.id}
    except ValueError as e:
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_approved", payload if 'payload' in dir() else {}, False, str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_approved", {}, False, str(e))
        raise HTTPException(status_code=500, detail="Webhook processing failed")


@webhook_router.post("/{tenant_id}/{partner_id}/loan-declined")
async def webhook_loan_declined(
    tenant_id: int,
    partner_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Webhook endpoint for loan declined events from fintech partners."""
    body = await request.body()
    signature = request.headers.get("X-Webhook-Signature") or request.headers.get("X-Signature")
    
    configs = PartnerConfigService.get_partner_configs(db, tenant_id)
    partner_config = next((c for c in configs if c.partner_id == partner_id), None)
    
    if partner_config and partner_config.webhook_secret:
        if not WebhookService.validate_webhook_signature(body, signature, partner_config.webhook_secret):
            WebhookService.log_webhook(db, tenant_id, partner_id, "loan_declined", {}, False, "Invalid signature")
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
    
    try:
        import json
        payload = json.loads(body)
        
        loan = WebhookService.process_loan_declined(
            db, tenant_id,
            external_loan_id=payload.get("external_loan_id"),
            decline_code=payload.get("decline_code"),
            decline_reason=payload.get("decline_reason")
        )
        
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_declined", payload, True)
        
        return {"success": True, "message": "Loan declined processed", "loan_id": loan.id}
    except ValueError as e:
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_declined", payload if 'payload' in dir() else {}, False, str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_declined", {}, False, str(e))
        raise HTTPException(status_code=500, detail="Webhook processing failed")


@webhook_router.post("/{tenant_id}/{partner_id}/loan-disbursed")
async def webhook_loan_disbursed(
    tenant_id: int,
    partner_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Webhook endpoint for loan disbursed events from fintech partners."""
    body = await request.body()
    signature = request.headers.get("X-Webhook-Signature") or request.headers.get("X-Signature")
    
    configs = PartnerConfigService.get_partner_configs(db, tenant_id)
    partner_config = next((c for c in configs if c.partner_id == partner_id), None)
    
    if partner_config and partner_config.webhook_secret:
        if not WebhookService.validate_webhook_signature(body, signature, partner_config.webhook_secret):
            WebhookService.log_webhook(db, tenant_id, partner_id, "loan_disbursed", {}, False, "Invalid signature")
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
    
    try:
        import json
        from datetime import datetime
        payload = json.loads(body)
        
        disbursement_date = payload.get("disbursement_date")
        if isinstance(disbursement_date, str):
            disbursement_date = datetime.fromisoformat(disbursement_date.replace("Z", "+00:00"))
        
        loan = WebhookService.process_loan_disbursed(
            db, tenant_id,
            external_loan_id=payload.get("external_loan_id"),
            disbursement_amount=payload.get("disbursement_amount"),
            disbursement_date=disbursement_date,
            disbursement_reference=payload.get("disbursement_reference")
        )
        
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_disbursed", payload, True)
        
        return {"success": True, "message": "Loan disbursed processed", "loan_id": loan.id}
    except ValueError as e:
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_disbursed", payload if 'payload' in dir() else {}, False, str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_disbursed", {}, False, str(e))
        raise HTTPException(status_code=500, detail="Webhook processing failed")


@webhook_router.post("/{tenant_id}/{partner_id}/emi-paid")
async def webhook_emi_paid(
    tenant_id: int,
    partner_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Webhook endpoint for EMI paid events from fintech partners."""
    body = await request.body()
    signature = request.headers.get("X-Webhook-Signature") or request.headers.get("X-Signature")
    
    configs = PartnerConfigService.get_partner_configs(db, tenant_id)
    partner_config = next((c for c in configs if c.partner_id == partner_id), None)
    
    if partner_config and partner_config.webhook_secret:
        if not WebhookService.validate_webhook_signature(body, signature, partner_config.webhook_secret):
            WebhookService.log_webhook(db, tenant_id, partner_id, "emi_paid", {}, False, "Invalid signature")
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
    
    try:
        import json
        from datetime import datetime
        payload = json.loads(body)
        
        payment_date = payload.get("payment_date")
        if isinstance(payment_date, str):
            payment_date = datetime.fromisoformat(payment_date.replace("Z", "+00:00"))
        
        repayment = WebhookService.process_emi_paid(
            db, tenant_id,
            external_loan_id=payload.get("external_loan_id"),
            emi_number=payload.get("emi_number"),
            amount_paid=payload.get("amount_paid"),
            payment_date=payment_date,
            payment_reference=payload.get("payment_reference"),
            payment_mode=payload.get("payment_mode")
        )
        
        WebhookService.log_webhook(db, tenant_id, partner_id, "emi_paid", payload, True)
        
        return {"success": True, "message": "EMI payment processed", "repayment_id": repayment.id}
    except ValueError as e:
        WebhookService.log_webhook(db, tenant_id, partner_id, "emi_paid", payload if 'payload' in dir() else {}, False, str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        WebhookService.log_webhook(db, tenant_id, partner_id, "emi_paid", {}, False, str(e))
        raise HTTPException(status_code=500, detail="Webhook processing failed")


@webhook_router.post("/{tenant_id}/{partner_id}/loan-closed")
async def webhook_loan_closed(
    tenant_id: int,
    partner_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Webhook endpoint for loan closed events from fintech partners."""
    body = await request.body()
    signature = request.headers.get("X-Webhook-Signature") or request.headers.get("X-Signature")
    
    configs = PartnerConfigService.get_partner_configs(db, tenant_id)
    partner_config = next((c for c in configs if c.partner_id == partner_id), None)
    
    if partner_config and partner_config.webhook_secret:
        if not WebhookService.validate_webhook_signature(body, signature, partner_config.webhook_secret):
            WebhookService.log_webhook(db, tenant_id, partner_id, "loan_closed", {}, False, "Invalid signature")
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
    
    try:
        import json
        from datetime import datetime
        payload = json.loads(body)
        
        closure_date = payload.get("closure_date")
        if isinstance(closure_date, str):
            closure_date = datetime.fromisoformat(closure_date.replace("Z", "+00:00"))
        
        loan = WebhookService.process_loan_closed(
            db, tenant_id,
            external_loan_id=payload.get("external_loan_id"),
            closure_date=closure_date,
            closure_type=payload.get("closure_type"),
            total_paid=payload.get("total_paid", 0.0)
        )
        
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_closed", payload, True)
        
        return {"success": True, "message": "Loan closure processed", "loan_id": loan.id}
    except ValueError as e:
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_closed", payload if 'payload' in dir() else {}, False, str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        WebhookService.log_webhook(db, tenant_id, partner_id, "loan_closed", {}, False, str(e))
        raise HTTPException(status_code=500, detail="Webhook processing failed")


@co_lender_router.post("/", response_model=CoLenderResponse, status_code=status.HTTP_201_CREATED)
async def create_co_lender(
    data: CoLenderCreate,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a new co-lender configuration (admin only)."""
    try:
        co_lender = CoLendingService.create_co_lender(
            db, tenant_id,
            name=data.name,
            co_lender_code=data.co_lender_code,
            partner_config_id=data.partner_config_id,
            min_share_percentage=data.min_share_percentage,
            max_share_percentage=data.max_share_percentage,
            default_share_percentage=data.default_share_percentage,
            min_loan_amount=data.min_loan_amount,
            max_loan_amount=data.max_loan_amount,
            priority=data.priority,
            preferred_loan_products=data.preferred_loan_products,
            risk_appetite=data.risk_appetite
        )
        return co_lender
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@co_lender_router.get("/", response_model=List[CoLenderResponse])
async def list_co_lenders(
    tenant_id: int,
    active_only: bool = True,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """List all co-lenders for a tenant."""
    return CoLendingService.get_co_lenders(db, tenant_id, active_only)


@co_lender_router.get("/{co_lender_id}", response_model=CoLenderResponse)
async def get_co_lender(
    co_lender_id: int,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Get a specific co-lender."""
    co_lender = CoLendingService.get_co_lender(db, co_lender_id, tenant_id)
    if not co_lender:
        raise HTTPException(status_code=404, detail="Co-lender not found")
    return co_lender


@co_lender_router.put("/{co_lender_id}", response_model=CoLenderResponse)
async def update_co_lender(
    co_lender_id: int,
    data: CoLenderUpdate,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Update a co-lender configuration (admin only)."""
    try:
        updates = data.model_dump(exclude_unset=True)
        co_lender = CoLendingService.update_co_lender(db, co_lender_id, tenant_id, updates)
        return co_lender
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@co_lender_router.post("/{co_lender_id}/deactivate", response_model=CoLenderResponse)
async def deactivate_co_lender(
    co_lender_id: int,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Deactivate a co-lender (admin only)."""
    try:
        co_lender = CoLendingService.deactivate_co_lender(db, co_lender_id, tenant_id)
        return co_lender
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@co_lender_router.get("/eligible/{loan_amount}")
async def get_eligible_co_lenders(
    loan_amount: float,
    tenant_id: int,
    loan_product: Optional[str] = None,
    risk_grade: Optional[str] = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
) -> List[CoLenderResponse]:
    """Get eligible co-lenders for a loan amount."""
    return CoLendingService.select_co_lenders_for_loan(
        db, tenant_id, loan_amount, loan_product, risk_grade
    )


@router.post("/{loan_request_id}/co-financing")
async def create_co_financing(
    loan_request_id: int,
    data: CoFinancingArrangement,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a co-financing arrangement for a loan (admin only)."""
    try:
        co_lender_splits = [s.model_dump() for s in data.co_lender_splits]
        result = CoLendingService.create_co_financing_arrangement(
            db, tenant_id, loan_request_id,
            data.primary_lender_share, co_lender_splits
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{loan_request_id}/co-financing")
async def get_co_financing(
    loan_request_id: int,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Get co-financing details for a loan."""
    result = CoLendingService.get_loan_co_financing(db, loan_request_id, tenant_id)
    if not result:
        raise HTTPException(status_code=404, detail="No co-financing arrangement found")
    return result


@router.post("/{loan_request_id}/distribute-emi/{repayment_id}")
async def distribute_emi(
    loan_request_id: int,
    repayment_id: int,
    amount_paid: float,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
) -> List[RepaymentDistributionResponse]:
    """Distribute an EMI payment among co-lenders (admin only)."""
    try:
        distributions = CoLendingService.distribute_emi_payment(
            db, tenant_id, repayment_id, amount_paid
        )
        return distributions
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{loan_request_id}/emi-distributions")
async def get_emi_distributions(
    loan_request_id: int,
    tenant_id: int,
    emi_number: Optional[int] = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Get EMI distribution details for a loan."""
    return CoLendingService.get_emi_distributions(db, loan_request_id, tenant_id, emi_number)


@co_lender_router.post("/splits/{split_id}/disburse", response_model=LoanSplitResponse)
async def mark_split_disbursed(
    split_id: int,
    tenant_id: int,
    disbursed_amount: float,
    external_reference: Optional[str] = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Mark a co-lender loan split as disbursed (admin only)."""
    try:
        split = CoLendingService.update_split_disbursement(
            db, split_id, tenant_id, disbursed_amount, external_reference
        )
        return split
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{loan_request_id}/restructure", response_model=LoanRestructuringResponse, status_code=status.HTTP_201_CREATED)
async def create_restructuring(
    loan_request_id: int,
    data: LoanRestructuringCreate,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Create a loan restructuring request."""
    try:
        restructuring = EMIManagementService.create_restructuring(
            db, tenant_id, loan_request_id,
            restructure_type=data.restructure_type,
            reason=data.reason,
            new_tenure_months=data.new_tenure_months,
            new_interest_rate=data.new_interest_rate,
            moratorium_months=data.moratorium_months
        )
        return restructuring
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/restructuring/{restructuring_id}/approve", response_model=LoanRestructuringResponse)
async def approve_restructuring(
    restructuring_id: int,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Approve a loan restructuring request (admin only)."""
    try:
        restructuring = EMIManagementService.approve_restructuring(
            db, restructuring_id, tenant_id, current_user.id
        )
        return restructuring
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{loan_request_id}/prepayment", response_model=PrepaymentResponse, status_code=status.HTTP_201_CREATED)
async def process_prepayment(
    loan_request_id: int,
    data: PrepaymentCreate,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Process a loan prepayment."""
    try:
        prepayment = EMIManagementService.process_prepayment(
            db, tenant_id, loan_request_id,
            prepayment_amount=data.prepayment_amount,
            prepayment_type=data.prepayment_type,
            reduce_tenure=data.reduce_tenure,
            payment_reference=data.payment_reference
        )
        return prepayment
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{loan_request_id}/foreclosure-quote", response_model=ForeclosureQuoteResponse)
async def get_foreclosure_quote(
    loan_request_id: int,
    data: ForeclosureQuoteRequest,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH, RoleChecker.RETAILER])),
    db: Session = Depends(get_db)
):
    """Get a foreclosure quote for a loan."""
    try:
        quote = EMIManagementService.get_foreclosure_quote(
            db, tenant_id, loan_request_id,
            as_of_date=data.as_of_date,
            waive_penalty_pct=data.waive_penalty_percentage
        )
        return quote
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{loan_request_id}/foreclose", response_model=ForeclosureResponse, status_code=status.HTTP_201_CREATED)
async def process_foreclosure(
    loan_request_id: int,
    data: ForeclosureCreate,
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Process loan foreclosure (admin only)."""
    try:
        foreclosure = EMIManagementService.process_foreclosure(
            db, tenant_id, loan_request_id,
            payment_reference=data.payment_reference,
            penalty_waiver=data.penalty_waiver
        )
        return foreclosure
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/check-overdue")
async def check_overdue_emis(
    tenant_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Check and escalate overdue EMIs for a tenant (admin only)."""
    try:
        results = EMIManagementService.check_overdue_emis(db, tenant_id)
        return {"escalations_created": len(results), "details": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{loan_request_id}/escalations", response_model=List[OverdueEscalationResponse])
async def get_loan_escalations(
    loan_request_id: int,
    tenant_id: int,
    resolved: Optional[bool] = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.FINTECH])),
    db: Session = Depends(get_db)
):
    """Get escalations for a loan."""
    return EMIManagementService.get_loan_escalations(db, tenant_id, loan_request_id, resolved)


@router.post("/escalations/{escalation_id}/resolve", response_model=OverdueEscalationResponse)
async def resolve_escalation(
    escalation_id: int,
    tenant_id: int,
    notes: Optional[str] = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Mark an escalation as resolved (admin only)."""
    try:
        escalation = EMIManagementService.resolve_escalation(db, escalation_id, tenant_id, notes)
        return escalation
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
