from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime


class CreditScoreRequest(BaseModel):
    retailer_id: int


class CreditScoreResponse(BaseModel):
    retailer_id: int
    score: int
    factors: Dict[str, Any]
    recommendation: str
    recommended_limit: float


class CreditLimitAssign(BaseModel):
    retailer_id: int
    limit_total: float = Field(..., gt=0)
    tenant_id: Optional[int] = None


class CreditLimitUpdate(BaseModel):
    limit_total: Optional[float] = Field(None, gt=0)
    status: Optional[str] = None


class CreditLimitAdjust(BaseModel):
    retailer_id: int
    new_limit: float = Field(..., gt=0)
    reason: str = Field(..., min_length=1, max_length=100)
    details: Optional[Dict[str, Any]] = None


class CreditLimitResponse(BaseModel):
    id: int
    retailer_id: int
    limit_total: float
    limit_available: float
    limit_utilized: float
    credit_score: Optional[int] = None
    status: str
    assigned_at: datetime
    
    class Config:
        from_attributes = True


class CreditLimitDetailResponse(CreditLimitResponse):
    score_factors: Optional[Dict[str, Any]] = None
    assigned_by: Optional[int] = None
    last_updated: Optional[datetime] = None
    is_blocked: Optional[bool] = None
    block_reason: Optional[str] = None
    delinquency_score: Optional[int] = None
    last_delinquency_check: Optional[datetime] = None


class CreditScoreHistoryResponse(BaseModel):
    id: int
    retailer_id: int
    score: int
    factors: Optional[Dict[str, Any]] = None
    calculated_at: datetime
    
    class Config:
        from_attributes = True


class CreditLimitHistoryResponse(BaseModel):
    id: int
    retailer_id: int
    credit_limit_id: int
    old_limit_total: Optional[float] = None
    new_limit_total: float
    old_limit_available: Optional[float] = None
    new_limit_available: float
    change_reason: str
    change_details: Optional[Dict[str, Any]] = None
    changed_by: Optional[int] = None
    changed_at: datetime
    
    class Config:
        from_attributes = True


class DelinquencyRecordCreate(BaseModel):
    retailer_id: int
    delinquency_type: str = Field(..., min_length=1, max_length=50)
    days_overdue: int = Field(0, ge=0)
    amount_overdue: float = Field(0.0, ge=0)
    invoice_id: Optional[int] = None
    notes: Optional[str] = Field(None, max_length=500)


class DelinquencyRecordResponse(BaseModel):
    id: int
    retailer_id: int
    invoice_id: Optional[int] = None
    delinquency_type: str
    days_overdue: int
    amount_overdue: float
    severity: str
    is_resolved: bool
    resolved_at: Optional[datetime] = None
    created_at: datetime
    notes: Optional[str] = None
    
    class Config:
        from_attributes = True


class DelinquencyCheckRequest(BaseModel):
    retailer_id: int
    auto_adjust_limit: bool = True


class DelinquencyCheckResponse(BaseModel):
    retailer_id: int
    delinquency_score: int
    adjustment_made: bool
    old_limit: float
    new_limit: float
    limit_available: float
    is_blocked: bool


class BlockRuleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    entity_type: str = Field(..., pattern="^(retailer|supplier)$")
    block_type: str = Field(..., pattern="^(soft|hard)$")
    condition_type: str = Field(..., min_length=1, max_length=50)
    operator: str = Field(..., pattern="^(gt|gte|lt|lte|eq|neq|in|not_in)$")
    threshold_value: str = Field(..., min_length=1, max_length=100)
    priority: int = Field(100, ge=1, le=1000)
    is_active: bool = True
    auto_remove_on_resolution: bool = True
    notification_message: Optional[str] = None


class BlockRuleUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    is_active: Optional[bool] = None
    priority: Optional[int] = Field(None, ge=1, le=1000)
    threshold_value: Optional[str] = Field(None, min_length=1, max_length=100)
    notification_message: Optional[str] = None
    auto_remove_on_resolution: Optional[bool] = None


class BlockRuleResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    name: str
    description: Optional[str] = None
    entity_type: str
    block_type: str
    condition_type: str
    operator: str
    threshold_value: str
    priority: int
    is_active: bool
    auto_remove_on_resolution: bool
    notification_message: Optional[str] = None
    created_by: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class ManualBlockCreate(BaseModel):
    entity_type: str = Field(..., pattern="^(retailer|supplier)$")
    entity_id: int
    block_type: str = Field(..., pattern="^(soft|hard)$")
    reason: str = Field(..., min_length=1, max_length=500)
    expires_at: Optional[datetime] = None


class BlockRecordResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    entity_type: str
    entity_id: int
    block_type: str
    block_rule_id: Optional[int] = None
    reason: str
    status: str
    triggered_value: Optional[str] = None
    blocked_at: datetime
    blocked_by: Optional[int] = None
    expires_at: Optional[datetime] = None
    removed_at: Optional[datetime] = None
    removed_by: Optional[int] = None
    removal_reason: Optional[str] = None
    
    class Config:
        from_attributes = True


class BlockRemoveRequest(BaseModel):
    removal_reason: str = Field(..., min_length=1, max_length=500)


class BlockOverrideCreate(BaseModel):
    block_record_id: int
    override_reason: str = Field(..., min_length=1, max_length=500)
    override_type: str = Field("temporary", pattern="^(temporary|permanent|single_use)$")
    transaction_limit: Optional[float] = Field(None, gt=0)
    valid_until: Optional[datetime] = None
    max_usage_count: Optional[int] = Field(None, gt=0)


class BlockOverrideResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    block_record_id: int
    override_reason: str
    override_type: str
    transaction_limit: Optional[float] = None
    valid_from: datetime
    valid_until: Optional[datetime] = None
    approved_by: int
    approved_at: datetime
    is_active: bool
    usage_count: int
    max_usage_count: Optional[int] = None
    
    class Config:
        from_attributes = True


class BlockCheckRequest(BaseModel):
    entity_type: str = Field(..., pattern="^(retailer|supplier)$")
    entity_id: int
    context: Optional[str] = Field(None, max_length=50)
    transaction_amount: Optional[float] = Field(None, gt=0)


class BlockCheckResponse(BaseModel):
    entity_type: str
    entity_id: int
    is_blocked: bool
    block_type: Optional[str] = None
    can_proceed: bool
    override_available: bool
    override_id: Optional[int] = None
    active_blocks: List[BlockRecordResponse] = Field(default_factory=list)
    triggered_rules: List[int] = Field(default_factory=list)
    message: Optional[str] = None


class BlockCheckLogResponse(BaseModel):
    id: int
    tenant_id: Optional[int] = None
    entity_type: str
    entity_id: int
    check_context: Optional[str] = None
    rules_evaluated: int
    rules_triggered: Optional[List[int]] = None
    block_applied: bool
    block_type_applied: Optional[str] = None
    override_used: bool
    override_id: Optional[int] = None
    final_decision: str
    checked_at: datetime
    checked_by: Optional[int] = None
    evaluation_data: Optional[Dict[str, Any]] = None
    
    class Config:
        from_attributes = True


class EntityBlockStatus(BaseModel):
    entity_type: str
    entity_id: int
    has_active_blocks: bool
    soft_block_count: int
    hard_block_count: int
    active_overrides: int
    can_transact: bool
    blocks: List[BlockRecordResponse] = Field(default_factory=list)
    overrides: List[BlockOverrideResponse] = Field(default_factory=list)
