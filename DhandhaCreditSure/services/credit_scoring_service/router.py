from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from core.database import get_db
from core.security import get_current_user, require_role, RoleChecker
from services.auth_service.models import User
from services.kyc_service.service import KYCService
from .schemas import (
    CreditScoreRequest, CreditScoreResponse, CreditLimitAssign, CreditLimitAdjust,
    CreditLimitResponse, CreditLimitDetailResponse, CreditScoreHistoryResponse,
    CreditLimitHistoryResponse, DelinquencyRecordCreate, DelinquencyRecordResponse,
    DelinquencyCheckRequest, DelinquencyCheckResponse,
    BlockRuleCreate, BlockRuleUpdate, BlockRuleResponse,
    ManualBlockCreate, BlockRecordResponse, BlockRemoveRequest,
    BlockOverrideCreate, BlockOverrideResponse,
    BlockCheckRequest, BlockCheckResponse, BlockCheckLogResponse, EntityBlockStatus
)
from .service import CreditScoringService, LimitChangeReason
from .block_engine import BlockRuleEngine

router = APIRouter(prefix="/credit", tags=["Credit Scoring"])


@router.post("/score/{retailer_id}", response_model=CreditScoreResponse)
async def calculate_credit_score(
    retailer_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Calculate credit score for a retailer (admin only)."""
    try:
        result = CreditScoringService.calculate_credit_score(db, retailer_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/limit/assign", response_model=CreditLimitDetailResponse)
async def assign_credit_limit(
    data: CreditLimitAssign,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Assign credit limit to a retailer (admin only)."""
    try:
        credit_limit = CreditScoringService.assign_credit_limit(db, data, current_user.id)
        return credit_limit
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/limit/me", response_model=CreditLimitResponse)
async def get_my_credit_limit(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current user's credit limit (retailer only)."""
    credit_limit = CreditScoringService.get_credit_limit_by_user(db, current_user.id)
    if not credit_limit:
        raise HTTPException(status_code=404, detail="Credit limit not found")
    return credit_limit


@router.get("/limit/{retailer_id}", response_model=CreditLimitDetailResponse)
async def get_retailer_credit_limit(
    retailer_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Get credit limit for a specific retailer (admin/supplier only)."""
    credit_limit = CreditScoringService.get_credit_limit(db, retailer_id)
    if not credit_limit:
        raise HTTPException(status_code=404, detail="Credit limit not found")
    return credit_limit


@router.get("/limits", response_model=List[CreditLimitResponse])
async def list_credit_limits(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List all credit limits (admin only)."""
    limits = CreditScoringService.get_all_credit_limits(db, skip=skip, limit=limit)
    return limits


@router.get("/score/history/{retailer_id}", response_model=List[CreditScoreHistoryResponse])
async def get_credit_score_history(
    retailer_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get credit score history for a retailer (admin only)."""
    history = CreditScoringService.get_score_history(db, retailer_id)
    return history


@router.post("/score-and-assign/{retailer_id}", response_model=CreditLimitDetailResponse)
async def auto_score_and_assign(
    retailer_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Auto-calculate score and assign recommended limit (admin only)."""
    try:
        score_result = CreditScoringService.calculate_credit_score(db, retailer_id)
        
        if score_result["recommendation"] == "APPROVE" and score_result["recommended_limit"] > 0:
            data = CreditLimitAssign(
                retailer_id=retailer_id,
                limit_total=score_result["recommended_limit"]
            )
            credit_limit = CreditScoringService.assign_credit_limit(db, data, current_user.id)
            return credit_limit
        else:
            raise HTTPException(
                status_code=400, 
                detail=f"Credit not approved. Recommendation: {score_result['recommendation']}"
            )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/limit/adjust", response_model=CreditLimitDetailResponse)
async def adjust_credit_limit(
    data: CreditLimitAdjust,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Dynamically adjust credit limit with history tracking (admin only)."""
    try:
        credit_limit = CreditScoringService.adjust_credit_limit(
            db=db,
            retailer_id=data.retailer_id,
            new_limit=data.new_limit,
            reason=data.reason,
            details=data.details,
            changed_by=current_user.id
        )
        return credit_limit
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/limit/history/{retailer_id}", response_model=List[CreditLimitHistoryResponse])
async def get_credit_limit_history(
    retailer_id: int,
    limit: int = 50,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get credit limit change history for a retailer (admin only)."""
    history = CreditScoringService.get_limit_history(db, retailer_id, limit=limit)
    return history


@router.post("/delinquency", response_model=DelinquencyRecordResponse)
async def record_delinquency(
    data: DelinquencyRecordCreate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Record a delinquency event for a retailer (admin only)."""
    try:
        record = CreditScoringService.record_delinquency(
            db=db,
            retailer_id=data.retailer_id,
            delinquency_type=data.delinquency_type,
            days_overdue=data.days_overdue,
            amount_overdue=data.amount_overdue,
            invoice_id=data.invoice_id,
            notes=data.notes
        )
        return record
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/delinquency/{retailer_id}", response_model=List[DelinquencyRecordResponse])
async def get_delinquency_records(
    retailer_id: int,
    include_resolved: bool = False,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get delinquency records for a retailer (admin only)."""
    records = CreditScoringService.get_delinquency_records(
        db, retailer_id, include_resolved=include_resolved
    )
    return records


@router.post("/delinquency/{delinquency_id}/resolve", response_model=DelinquencyRecordResponse)
async def resolve_delinquency(
    delinquency_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Mark a delinquency record as resolved (admin only)."""
    try:
        record = CreditScoringService.resolve_delinquency(db, delinquency_id)
        return record
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/delinquency/check", response_model=DelinquencyCheckResponse)
async def check_delinquency(
    data: DelinquencyCheckRequest,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Check retailer for delinquency and optionally auto-adjust limit (admin only)."""
    try:
        result = CreditScoringService.check_and_update_delinquency(
            db=db,
            retailer_id=data.retailer_id,
            auto_adjust_limit=data.auto_adjust_limit
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/blocks/rules", response_model=BlockRuleResponse)
async def create_block_rule(
    data: BlockRuleCreate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a new block rule (admin only)."""
    try:
        rule = BlockRuleEngine.create_rule(
            db=db,
            name=data.name,
            entity_type=data.entity_type,
            block_type=data.block_type,
            condition_type=data.condition_type,
            operator=data.operator,
            threshold_value=data.threshold_value,
            tenant_id=current_user.tenant_id,
            description=data.description,
            priority=data.priority,
            is_active=data.is_active,
            auto_remove_on_resolution=data.auto_remove_on_resolution,
            notification_message=data.notification_message,
            created_by=current_user.id
        )
        return rule
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/blocks/rules", response_model=List[BlockRuleResponse])
async def list_block_rules(
    entity_type: Optional[str] = Query(None, pattern="^(retailer|supplier)$"),
    block_type: Optional[str] = Query(None, pattern="^(soft|hard)$"),
    is_active: Optional[bool] = None,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """List block rules (admin only)."""
    rules = BlockRuleEngine.get_rules(
        db=db,
        tenant_id=current_user.tenant_id,
        entity_type=entity_type,
        block_type=block_type,
        is_active=is_active
    )
    return rules


@router.put("/blocks/rules/{rule_id}", response_model=BlockRuleResponse)
async def update_block_rule(
    rule_id: int,
    data: BlockRuleUpdate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Update a block rule (admin only)."""
    try:
        updates = data.model_dump(exclude_unset=True)
        rule = BlockRuleEngine.update_rule(
            db=db,
            rule_id=rule_id,
            tenant_id=current_user.tenant_id,
            updates=updates
        )
        return rule
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/blocks/rules/{rule_id}")
async def delete_block_rule(
    rule_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Deactivate a block rule (admin only)."""
    try:
        BlockRuleEngine.delete_rule(db, rule_id, current_user.tenant_id)
        return {"message": "Block rule deactivated"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/blocks/rules/seed-defaults")
async def seed_default_block_rules(
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Seed default block rules for the tenant (admin only)."""
    rules = BlockRuleEngine.seed_default_rules(
        db=db,
        tenant_id=current_user.tenant_id,
        created_by=current_user.id
    )
    return {"message": f"Created {len(rules)} default block rules"}


@router.post("/blocks/check", response_model=BlockCheckResponse)
async def check_entity_blocks(
    data: BlockCheckRequest,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Check if an entity is blocked (admin/supplier only)."""
    try:
        result = BlockRuleEngine.check_entity_blocks(
            db=db,
            entity_type=data.entity_type,
            entity_id=data.entity_id,
            tenant_id=current_user.tenant_id,
            context=data.context,
            transaction_amount=data.transaction_amount,
            checked_by=current_user.id,
            apply_blocks=True
        )
        return BlockCheckResponse(
            entity_type=result["entity_type"],
            entity_id=result["entity_id"],
            is_blocked=result["is_blocked"],
            block_type=result["block_type"],
            can_proceed=result["can_proceed"],
            override_available=result["override_available"],
            override_id=result["override_id"],
            active_blocks=[BlockRecordResponse.model_validate(b) for b in result["active_blocks"]],
            triggered_rules=result["triggered_rules"],
            message=result["message"]
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/blocks/manual", response_model=BlockRecordResponse)
async def apply_manual_block(
    data: ManualBlockCreate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Apply a manual block on an entity (admin only)."""
    try:
        block = BlockRuleEngine.apply_manual_block(
            db=db,
            entity_type=data.entity_type,
            entity_id=data.entity_id,
            block_type=data.block_type,
            reason=data.reason,
            tenant_id=current_user.tenant_id,
            blocked_by=current_user.id,
            expires_at=data.expires_at
        )
        return block
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/blocks/{block_id}", response_model=BlockRecordResponse)
async def remove_block(
    block_id: int,
    data: BlockRemoveRequest,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Remove an active block (admin only)."""
    try:
        block = BlockRuleEngine.remove_block(
            db=db,
            block_id=block_id,
            tenant_id=current_user.tenant_id,
            removal_reason=data.removal_reason,
            removed_by=current_user.id
        )
        return block
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/blocks/status/{entity_type}/{entity_id}", response_model=EntityBlockStatus)
async def get_entity_block_status(
    entity_type: str,
    entity_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN, RoleChecker.SUPPLIER])),
    db: Session = Depends(get_db)
):
    """Get comprehensive block status for an entity (admin/supplier only)."""
    try:
        result = BlockRuleEngine.get_entity_block_status(
            db=db,
            entity_type=entity_type,
            entity_id=entity_id,
            tenant_id=current_user.tenant_id
        )
        return EntityBlockStatus(
            entity_type=result["entity_type"],
            entity_id=result["entity_id"],
            has_active_blocks=result["has_active_blocks"],
            soft_block_count=result["soft_block_count"],
            hard_block_count=result["hard_block_count"],
            active_overrides=result["active_overrides"],
            can_transact=result["can_transact"],
            blocks=[BlockRecordResponse.model_validate(b) for b in result["blocks"]],
            overrides=[BlockOverrideResponse.model_validate(o) for o in result["overrides"]]
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/blocks/overrides", response_model=BlockOverrideResponse)
async def create_block_override(
    data: BlockOverrideCreate,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create an override for a soft block (admin only)."""
    try:
        override = BlockRuleEngine.create_override(
            db=db,
            block_record_id=data.block_record_id,
            tenant_id=current_user.tenant_id,
            override_reason=data.override_reason,
            approved_by=current_user.id,
            override_type=data.override_type,
            transaction_limit=data.transaction_limit,
            valid_until=data.valid_until,
            max_usage_count=data.max_usage_count
        )
        return override
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/blocks/overrides/{override_id}", response_model=BlockOverrideResponse)
async def revoke_block_override(
    override_id: int,
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Revoke an active override (admin only)."""
    try:
        override = BlockRuleEngine.revoke_override(
            db=db,
            override_id=override_id,
            tenant_id=current_user.tenant_id
        )
        return override
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/blocks/logs/{entity_type}/{entity_id}", response_model=List[BlockCheckLogResponse])
async def get_block_check_logs(
    entity_type: str,
    entity_id: int,
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_role([RoleChecker.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get block check history for an entity (admin only)."""
    logs = BlockRuleEngine.get_block_check_logs(
        db=db,
        entity_type=entity_type,
        entity_id=entity_id,
        tenant_id=current_user.tenant_id,
        limit=limit
    )
    return logs
