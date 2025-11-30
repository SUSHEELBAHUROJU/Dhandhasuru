from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple
from core.event_bus import event_bus, EventTopics
from core.logging_config import get_logger
from services.kyc_service.models import Retailer, Supplier, KYCStatus
from services.invoice_service.models import Invoice, InvoiceStatus
from services.payments_service.models import Payment
from .models import (
    CreditLimit, DelinquencyRecord, BlockRule, BlockRecord, BlockOverride,
    BlockCheckLog, BlockType, BlockStatus, EntityType, RuleConditionType, RuleOperator
)

logger = get_logger(__name__)


class BlockRuleEngine:
    """
    Rule engine for evaluating and applying soft/hard blocks on retailers and suppliers.
    
    Supports configurable rules with various conditions:
    - Credit utilization percentage
    - Delinquency score thresholds
    - Overdue invoice counts
    - Days since last payment
    - KYC status checks
    - Credit score thresholds
    - Default count limits
    """
    
    @staticmethod
    def create_rule(
        db: Session,
        name: str,
        entity_type: str,
        block_type: str,
        condition_type: str,
        operator: str,
        threshold_value: str,
        tenant_id: int = None,
        description: str = None,
        priority: int = 100,
        is_active: bool = True,
        auto_remove_on_resolution: bool = True,
        notification_message: str = None,
        created_by: int = None
    ) -> BlockRule:
        """Create a new block rule."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        rule = BlockRule(
            tenant_id=tenant_id,
            name=name,
            description=description,
            entity_type=entity_type,
            block_type=block_type,
            condition_type=condition_type,
            operator=operator,
            threshold_value=threshold_value,
            priority=priority,
            is_active=is_active,
            auto_remove_on_resolution=auto_remove_on_resolution,
            notification_message=notification_message,
            created_by=created_by
        )
        db.add(rule)
        db.commit()
        db.refresh(rule)
        
        logger.info(f"Block rule created: {rule.id} - {name}")
        return rule
    
    @staticmethod
    def update_rule(
        db: Session,
        rule_id: int,
        tenant_id: int,
        updates: Dict[str, Any]
    ) -> BlockRule:
        """Update an existing block rule."""
        rule = db.query(BlockRule).filter(
            BlockRule.id == rule_id,
            BlockRule.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not rule:
            raise ValueError("Block rule not found or does not belong to this tenant")
        
        allowed_fields = [
            'name', 'description', 'is_active', 'priority',
            'threshold_value', 'notification_message', 'auto_remove_on_resolution'
        ]
        
        for field, value in updates.items():
            if field in allowed_fields and value is not None:
                setattr(rule, field, value)
        
        db.commit()
        db.refresh(rule)
        
        logger.info(f"Block rule updated: {rule_id}")
        return rule
    
    @staticmethod
    def delete_rule(db: Session, rule_id: int, tenant_id: int) -> bool:
        """Delete a block rule (soft delete by deactivating)."""
        rule = db.query(BlockRule).filter(
            BlockRule.id == rule_id,
            BlockRule.tenant_id == tenant_id
        ).with_for_update().first()
        
        if not rule:
            raise ValueError("Block rule not found or does not belong to this tenant")
        
        rule.is_active = False
        db.commit()
        
        logger.info(f"Block rule deactivated: {rule_id}")
        return True
    
    @staticmethod
    def get_rules(
        db: Session,
        tenant_id: int,
        entity_type: str = None,
        block_type: str = None,
        is_active: bool = None
    ) -> List[BlockRule]:
        """Get block rules with optional filters."""
        query = db.query(BlockRule).filter(BlockRule.tenant_id == tenant_id)
        
        if entity_type:
            query = query.filter(BlockRule.entity_type == entity_type)
        if block_type:
            query = query.filter(BlockRule.block_type == block_type)
        if is_active is not None:
            query = query.filter(BlockRule.is_active == is_active)
        
        return query.order_by(BlockRule.priority.asc()).all()
    
    @staticmethod
    def _get_entity_data(
        db: Session,
        entity_type: str,
        entity_id: int,
        tenant_id: int
    ) -> Dict[str, Any]:
        """Gather all data needed for rule evaluation."""
        data = {}
        
        if entity_type == EntityType.RETAILER.value:
            retailer = db.query(Retailer).filter(
                Retailer.id == entity_id,
                Retailer.tenant_id == tenant_id
            ).first()
            
            if not retailer:
                raise ValueError("Retailer not found")
            
            data['kyc_status'] = retailer.kyc_status
            
            credit_limit = db.query(CreditLimit).filter(
                CreditLimit.retailer_id == entity_id,
                CreditLimit.tenant_id == tenant_id
            ).first()
            
            if credit_limit:
                data['credit_score'] = credit_limit.credit_score or 0
                data['delinquency_score'] = credit_limit.delinquency_score or 0
                data['limit_total'] = credit_limit.limit_total
                data['limit_utilized'] = credit_limit.limit_utilized
                if credit_limit.limit_total > 0:
                    data['credit_utilization_pct'] = (credit_limit.limit_utilized / credit_limit.limit_total) * 100
                else:
                    data['credit_utilization_pct'] = 0
            else:
                data['credit_score'] = 0
                data['delinquency_score'] = 0
                data['limit_total'] = 0
                data['limit_utilized'] = 0
                data['credit_utilization_pct'] = 0
            
            overdue_invoices = db.query(Invoice).filter(
                Invoice.retailer_id == entity_id,
                Invoice.tenant_id == tenant_id,
                Invoice.status.in_([
                    InvoiceStatus.OVERDUE.value,
                    InvoiceStatus.DEFAULTED.value
                ])
            ).all()
            
            data['overdue_invoices_count'] = len(overdue_invoices)
            data['overdue_amount'] = sum(inv.total_amount or 0 for inv in overdue_invoices)
            
            default_count = db.query(Invoice).filter(
                Invoice.retailer_id == entity_id,
                Invoice.tenant_id == tenant_id,
                Invoice.status == InvoiceStatus.DEFAULTED.value
            ).count()
            data['default_count'] = default_count
            
            last_payment = db.query(Payment).filter(
                Payment.retailer_id == entity_id,
                Payment.tenant_id == tenant_id,
                Payment.status == "completed"
            ).order_by(Payment.created_at.desc()).first()
            
            if last_payment:
                days_since = (datetime.utcnow() - last_payment.created_at).days
                data['days_since_last_payment'] = days_since
            else:
                data['days_since_last_payment'] = 999
        
        elif entity_type == EntityType.SUPPLIER.value:
            supplier = db.query(Supplier).filter(
                Supplier.id == entity_id,
                Supplier.tenant_id == tenant_id
            ).first()
            
            if not supplier:
                raise ValueError("Supplier not found")
            
            data['kyc_status'] = supplier.kyc_status
            data['is_verified'] = supplier.is_verified
        
        return data
    
    @staticmethod
    def _evaluate_condition(
        condition_type: str,
        operator: str,
        threshold_value: str,
        entity_data: Dict[str, Any]
    ) -> Tuple[bool, Any]:
        """Evaluate a single rule condition against entity data."""
        actual_value = entity_data.get(condition_type)
        
        if actual_value is None:
            return False, None
        
        try:
            if condition_type in ['credit_utilization_pct', 'overdue_amount']:
                threshold = float(threshold_value)
                actual = float(actual_value)
            elif condition_type in ['delinquency_score', 'overdue_invoices_count', 
                                    'days_since_last_payment', 'credit_score', 'default_count']:
                threshold = int(threshold_value)
                actual = int(actual_value)
            elif condition_type == 'kyc_status':
                threshold = threshold_value
                actual = str(actual_value)
            else:
                threshold = threshold_value
                actual = actual_value
        except (ValueError, TypeError):
            return False, actual_value
        
        if operator == RuleOperator.GT.value:
            triggered = actual > threshold
        elif operator == RuleOperator.GTE.value:
            triggered = actual >= threshold
        elif operator == RuleOperator.LT.value:
            triggered = actual < threshold
        elif operator == RuleOperator.LTE.value:
            triggered = actual <= threshold
        elif operator == RuleOperator.EQ.value:
            triggered = actual == threshold
        elif operator == RuleOperator.NEQ.value:
            triggered = actual != threshold
        elif operator == RuleOperator.IN.value:
            values = [v.strip() for v in str(threshold_value).split(',')]
            triggered = str(actual) in values
        elif operator == RuleOperator.NOT_IN.value:
            values = [v.strip() for v in str(threshold_value).split(',')]
            triggered = str(actual) not in values
        else:
            triggered = False
        
        return triggered, actual_value
    
    @staticmethod
    def check_entity_blocks(
        db: Session,
        entity_type: str,
        entity_id: int,
        tenant_id: int,
        context: str = None,
        transaction_amount: float = None,
        checked_by: int = None,
        apply_blocks: bool = True
    ) -> Dict[str, Any]:
        """
        Check an entity against all active block rules and return block status.
        
        Args:
            db: Database session
            entity_type: 'retailer' or 'supplier'
            entity_id: Entity ID
            tenant_id: Tenant ID
            context: Optional context (e.g., 'invoice_creation', 'guarantee_activation')
            transaction_amount: Optional transaction amount for limit checks
            checked_by: User ID performing the check
            apply_blocks: Whether to create block records for triggered rules
        
        Returns:
            Dict with block status, can_proceed, active_blocks, etc.
        """
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        entity_data = BlockRuleEngine._get_entity_data(db, entity_type, entity_id, tenant_id)
        
        rules = BlockRuleEngine.get_rules(
            db, tenant_id, entity_type=entity_type, is_active=True
        )
        
        active_blocks = db.query(BlockRecord).filter(
            BlockRecord.entity_type == entity_type,
            BlockRecord.entity_id == entity_id,
            BlockRecord.tenant_id == tenant_id,
            BlockRecord.status == BlockStatus.ACTIVE.value,
            or_(
                BlockRecord.expires_at.is_(None),
                BlockRecord.expires_at > datetime.utcnow()
            )
        ).all()
        
        has_hard_block = any(b.block_type == BlockType.HARD.value for b in active_blocks)
        has_soft_block = any(b.block_type == BlockType.SOFT.value for b in active_blocks)
        
        active_override = None
        can_proceed_with_override = False
        
        if has_soft_block and not has_hard_block:
            soft_block_ids = [b.id for b in active_blocks if b.block_type == BlockType.SOFT.value]
            override = db.query(BlockOverride).filter(
                BlockOverride.block_record_id.in_(soft_block_ids),
                BlockOverride.tenant_id == tenant_id,
                BlockOverride.is_active == True,
                or_(
                    BlockOverride.valid_until.is_(None),
                    BlockOverride.valid_until > datetime.utcnow()
                )
            ).first()
            
            if override:
                if override.max_usage_count is None or override.usage_count < override.max_usage_count:
                    if transaction_amount is None or override.transaction_limit is None or transaction_amount <= override.transaction_limit:
                        active_override = override
                        can_proceed_with_override = True
        
        triggered_rules = []
        new_blocks = []
        
        for rule in rules:
            triggered, actual_value = BlockRuleEngine._evaluate_condition(
                rule.condition_type,
                rule.operator,
                rule.threshold_value,
                entity_data
            )
            
            if triggered:
                triggered_rules.append(rule.id)
                
                existing_block = next(
                    (b for b in active_blocks if b.block_rule_id == rule.id),
                    None
                )
                
                if not existing_block and apply_blocks:
                    block = BlockRecord(
                        tenant_id=tenant_id,
                        entity_type=entity_type,
                        entity_id=entity_id,
                        block_type=rule.block_type,
                        block_rule_id=rule.id,
                        reason=rule.notification_message or f"Rule triggered: {rule.name}",
                        status=BlockStatus.ACTIVE.value,
                        triggered_value=str(actual_value),
                        blocked_by=checked_by
                    )
                    db.add(block)
                    new_blocks.append(block)
                    
                    if rule.block_type == BlockType.HARD.value:
                        has_hard_block = True
                    else:
                        has_soft_block = True
        
        if new_blocks:
            db.flush()
            for block in new_blocks:
                active_blocks.append(block)
        
        is_blocked = has_hard_block or has_soft_block
        can_proceed = not has_hard_block and (not has_soft_block or can_proceed_with_override)
        
        if can_proceed_with_override and active_override:
            active_override.usage_count += 1
            db.flush()
        
        block_type_applied = None
        if has_hard_block:
            block_type_applied = BlockType.HARD.value
        elif has_soft_block:
            block_type_applied = BlockType.SOFT.value
        
        if is_blocked:
            final_decision = "blocked" if not can_proceed else "override_allowed"
        else:
            final_decision = "allowed"
        
        block_state_changed = False
        block_event_payload = None
        unblock_event_payload = None
        
        if entity_type == EntityType.RETAILER.value:
            credit_limit = db.query(CreditLimit).filter(
                CreditLimit.retailer_id == entity_id,
                CreditLimit.tenant_id == tenant_id
            ).with_for_update().first()
            
            if credit_limit:
                if has_hard_block and not credit_limit.is_blocked:
                    hard_block = next(
                        (b for b in active_blocks if b.block_type == BlockType.HARD.value),
                        None
                    )
                    credit_limit.is_blocked = True
                    credit_limit.block_reason = hard_block.reason if hard_block else "Hard block active"
                    block_state_changed = True
                    block_event_payload = {
                        "entity_type": entity_type,
                        "entity_id": entity_id,
                        "tenant_id": tenant_id,
                        "block_type": BlockType.HARD.value,
                        "reason": credit_limit.block_reason,
                        "rule_triggered": True
                    }
                elif not has_hard_block and credit_limit.is_blocked:
                    credit_limit.is_blocked = False
                    credit_limit.block_reason = None
                    block_state_changed = True
                    unblock_event_payload = {
                        "entity_type": entity_type,
                        "entity_id": entity_id,
                        "tenant_id": tenant_id,
                        "reason": "All hard blocks cleared"
                    }
        
        check_log = BlockCheckLog(
            tenant_id=tenant_id,
            entity_type=entity_type,
            entity_id=entity_id,
            check_context=context,
            rules_evaluated=len(rules),
            rules_triggered=triggered_rules if triggered_rules else None,
            block_applied=len(new_blocks) > 0,
            block_type_applied=block_type_applied,
            override_used=can_proceed_with_override,
            override_id=active_override.id if active_override else None,
            final_decision=final_decision,
            checked_by=checked_by,
            evaluation_data=entity_data
        )
        db.add(check_log)
        
        db.commit()
        
        if block_event_payload:
            event_bus.publish(EventTopics.ENTITY_BLOCKED, block_event_payload)
        if unblock_event_payload:
            event_bus.publish(EventTopics.ENTITY_UNBLOCKED, unblock_event_payload)
        
        message = None
        if has_hard_block:
            message = "Transaction blocked due to policy violation. Contact support for assistance."
        elif has_soft_block and not can_proceed_with_override:
            message = "Transaction requires approval. Please contact your account manager."
        elif can_proceed_with_override:
            message = "Transaction approved with override."
        
        event_bus.publish(EventTopics.ENTITY_BLOCK_CHECKED, {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "tenant_id": tenant_id,
            "is_blocked": is_blocked,
            "can_proceed": can_proceed,
            "block_type": block_type_applied,
            "triggered_rules": triggered_rules,
            "context": context
        })
        
        return {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "is_blocked": is_blocked,
            "block_type": block_type_applied,
            "can_proceed": can_proceed,
            "override_available": has_soft_block and not has_hard_block,
            "override_id": active_override.id if active_override else None,
            "active_blocks": active_blocks,
            "triggered_rules": triggered_rules,
            "message": message
        }
    
    @staticmethod
    def apply_manual_block(
        db: Session,
        entity_type: str,
        entity_id: int,
        block_type: str,
        reason: str,
        tenant_id: int,
        blocked_by: int = None,
        expires_at: datetime = None
    ) -> BlockRecord:
        """Apply a manual block on an entity."""
        if not tenant_id:
            raise ValueError("tenant_id is required")
        
        if entity_type == EntityType.RETAILER.value:
            entity = db.query(Retailer).filter(
                Retailer.id == entity_id,
                Retailer.tenant_id == tenant_id
            ).first()
        else:
            entity = db.query(Supplier).filter(
                Supplier.id == entity_id,
                Supplier.tenant_id == tenant_id
            ).first()
        
        if not entity:
            raise ValueError(f"{entity_type.capitalize()} not found")
        
        block = BlockRecord(
            tenant_id=tenant_id,
            entity_type=entity_type,
            entity_id=entity_id,
            block_type=block_type,
            reason=reason,
            status=BlockStatus.ACTIVE.value,
            blocked_by=blocked_by,
            expires_at=expires_at
        )
        db.add(block)
        
        if entity_type == EntityType.RETAILER.value and block_type == BlockType.HARD.value:
            credit_limit = db.query(CreditLimit).filter(
                CreditLimit.retailer_id == entity_id,
                CreditLimit.tenant_id == tenant_id
            ).with_for_update().first()
            
            if credit_limit:
                credit_limit.is_blocked = True
                credit_limit.block_reason = reason
        
        db.commit()
        db.refresh(block)
        
        event_bus.publish(EventTopics.ENTITY_BLOCKED, {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "tenant_id": tenant_id,
            "block_type": block_type,
            "reason": reason,
            "manual": True
        })
        
        logger.info(f"Manual block applied: {entity_type} {entity_id} - {block_type}")
        return block
    
    @staticmethod
    def remove_block(
        db: Session,
        block_id: int,
        tenant_id: int,
        removal_reason: str,
        removed_by: int = None
    ) -> BlockRecord:
        """Remove an active block."""
        block = db.query(BlockRecord).filter(
            BlockRecord.id == block_id,
            BlockRecord.tenant_id == tenant_id,
            BlockRecord.status == BlockStatus.ACTIVE.value
        ).with_for_update().first()
        
        if not block:
            raise ValueError("Block not found or already removed")
        
        block.status = BlockStatus.REMOVED.value
        block.removed_at = datetime.utcnow()
        block.removed_by = removed_by
        block.removal_reason = removal_reason
        
        remaining_blocks = db.query(BlockRecord).filter(
            BlockRecord.entity_type == block.entity_type,
            BlockRecord.entity_id == block.entity_id,
            BlockRecord.tenant_id == tenant_id,
            BlockRecord.status == BlockStatus.ACTIVE.value,
            BlockRecord.id != block_id,
            BlockRecord.block_type == BlockType.HARD.value
        ).count()
        
        if remaining_blocks == 0 and block.entity_type == EntityType.RETAILER.value:
            credit_limit = db.query(CreditLimit).filter(
                CreditLimit.retailer_id == block.entity_id,
                CreditLimit.tenant_id == tenant_id
            ).with_for_update().first()
            
            if credit_limit and credit_limit.is_blocked:
                credit_limit.is_blocked = False
                credit_limit.block_reason = None
        
        db.commit()
        db.refresh(block)
        
        event_bus.publish(EventTopics.ENTITY_UNBLOCKED, {
            "entity_type": block.entity_type,
            "entity_id": block.entity_id,
            "tenant_id": tenant_id,
            "block_id": block_id,
            "removal_reason": removal_reason
        })
        
        logger.info(f"Block removed: {block_id}")
        return block
    
    @staticmethod
    def create_override(
        db: Session,
        block_record_id: int,
        tenant_id: int,
        override_reason: str,
        approved_by: int,
        override_type: str = "temporary",
        transaction_limit: float = None,
        valid_until: datetime = None,
        max_usage_count: int = None
    ) -> BlockOverride:
        """Create an override for a soft block."""
        block = db.query(BlockRecord).filter(
            BlockRecord.id == block_record_id,
            BlockRecord.tenant_id == tenant_id,
            BlockRecord.status == BlockStatus.ACTIVE.value
        ).first()
        
        if not block:
            raise ValueError("Block not found or not active")
        
        if block.block_type == BlockType.HARD.value:
            raise ValueError("Cannot override hard blocks")
        
        override = BlockOverride(
            tenant_id=tenant_id,
            block_record_id=block_record_id,
            override_reason=override_reason,
            override_type=override_type,
            transaction_limit=transaction_limit,
            valid_until=valid_until,
            approved_by=approved_by,
            max_usage_count=max_usage_count
        )
        db.add(override)
        
        block.status = BlockStatus.OVERRIDDEN.value
        
        db.commit()
        db.refresh(override)
        
        logger.info(f"Override created: {override.id} for block {block_record_id}")
        return override
    
    @staticmethod
    def revoke_override(
        db: Session,
        override_id: int,
        tenant_id: int
    ) -> BlockOverride:
        """Revoke an active override."""
        override = db.query(BlockOverride).filter(
            BlockOverride.id == override_id,
            BlockOverride.tenant_id == tenant_id,
            BlockOverride.is_active == True
        ).with_for_update().first()
        
        if not override:
            raise ValueError("Override not found or already revoked")
        
        override.is_active = False
        
        block = db.query(BlockRecord).filter(
            BlockRecord.id == override.block_record_id,
            BlockRecord.tenant_id == tenant_id
        ).with_for_update().first()
        
        if block and block.status == BlockStatus.OVERRIDDEN.value:
            block.status = BlockStatus.ACTIVE.value
        
        db.commit()
        db.refresh(override)
        
        logger.info(f"Override revoked: {override_id}")
        return override
    
    @staticmethod
    def get_entity_block_status(
        db: Session,
        entity_type: str,
        entity_id: int,
        tenant_id: int
    ) -> Dict[str, Any]:
        """Get comprehensive block status for an entity."""
        active_blocks = db.query(BlockRecord).filter(
            BlockRecord.entity_type == entity_type,
            BlockRecord.entity_id == entity_id,
            BlockRecord.tenant_id == tenant_id,
            BlockRecord.status.in_([BlockStatus.ACTIVE.value, BlockStatus.OVERRIDDEN.value]),
            or_(
                BlockRecord.expires_at.is_(None),
                BlockRecord.expires_at > datetime.utcnow()
            )
        ).all()
        
        block_ids = [b.id for b in active_blocks]
        active_overrides = []
        if block_ids:
            active_overrides = db.query(BlockOverride).filter(
                BlockOverride.block_record_id.in_(block_ids),
                BlockOverride.tenant_id == tenant_id,
                BlockOverride.is_active == True,
                or_(
                    BlockOverride.valid_until.is_(None),
                    BlockOverride.valid_until > datetime.utcnow()
                )
            ).all()
        
        soft_blocks = [b for b in active_blocks if b.block_type == BlockType.SOFT.value]
        hard_blocks = [b for b in active_blocks if b.block_type == BlockType.HARD.value]
        
        has_hard_block = len(hard_blocks) > 0
        has_soft_block = len(soft_blocks) > 0
        has_active_override = len(active_overrides) > 0
        
        can_transact = not has_hard_block and (not has_soft_block or has_active_override)
        
        return {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "has_active_blocks": len(active_blocks) > 0,
            "soft_block_count": len(soft_blocks),
            "hard_block_count": len(hard_blocks),
            "active_overrides": len(active_overrides),
            "can_transact": can_transact,
            "blocks": active_blocks,
            "overrides": active_overrides
        }
    
    @staticmethod
    def get_block_check_logs(
        db: Session,
        entity_type: str,
        entity_id: int,
        tenant_id: int,
        limit: int = 50
    ) -> List[BlockCheckLog]:
        """Get block check history for an entity."""
        return db.query(BlockCheckLog).filter(
            BlockCheckLog.entity_type == entity_type,
            BlockCheckLog.entity_id == entity_id,
            BlockCheckLog.tenant_id == tenant_id
        ).order_by(BlockCheckLog.checked_at.desc()).limit(limit).all()
    
    @staticmethod
    def seed_default_rules(db: Session, tenant_id: int, created_by: int = None) -> List[BlockRule]:
        """Seed default block rules for a tenant."""
        default_rules = [
            {
                "name": "High Credit Utilization Soft Block",
                "description": "Soft block when credit utilization exceeds 90%",
                "entity_type": EntityType.RETAILER.value,
                "block_type": BlockType.SOFT.value,
                "condition_type": RuleConditionType.CREDIT_UTILIZATION_PCT.value,
                "operator": RuleOperator.GTE.value,
                "threshold_value": "90",
                "priority": 100,
                "notification_message": "Credit utilization is very high. Additional transactions require approval."
            },
            {
                "name": "Critical Delinquency Hard Block",
                "description": "Hard block when delinquency score reaches critical level",
                "entity_type": EntityType.RETAILER.value,
                "block_type": BlockType.HARD.value,
                "condition_type": RuleConditionType.DELINQUENCY_SCORE.value,
                "operator": RuleOperator.GTE.value,
                "threshold_value": "80",
                "priority": 10,
                "notification_message": "Account blocked due to critical delinquency. Contact support."
            },
            {
                "name": "Multiple Overdue Invoices Soft Block",
                "description": "Soft block when retailer has 3+ overdue invoices",
                "entity_type": EntityType.RETAILER.value,
                "block_type": BlockType.SOFT.value,
                "condition_type": RuleConditionType.OVERDUE_INVOICES_COUNT.value,
                "operator": RuleOperator.GTE.value,
                "threshold_value": "3",
                "priority": 50,
                "notification_message": "Multiple overdue invoices detected. Payment required."
            },
            {
                "name": "Default History Hard Block",
                "description": "Hard block for retailers with 2+ defaults",
                "entity_type": EntityType.RETAILER.value,
                "block_type": BlockType.HARD.value,
                "condition_type": RuleConditionType.DEFAULT_COUNT.value,
                "operator": RuleOperator.GTE.value,
                "threshold_value": "2",
                "priority": 5,
                "notification_message": "Account blocked due to default history."
            },
            {
                "name": "No Payment Activity Soft Block",
                "description": "Soft block when no payment received in 90 days",
                "entity_type": EntityType.RETAILER.value,
                "block_type": BlockType.SOFT.value,
                "condition_type": RuleConditionType.DAYS_SINCE_LAST_PAYMENT.value,
                "operator": RuleOperator.GTE.value,
                "threshold_value": "90",
                "priority": 80,
                "notification_message": "No recent payment activity. Account under review."
            },
            {
                "name": "Low Credit Score Hard Block",
                "description": "Hard block for credit scores below 400",
                "entity_type": EntityType.RETAILER.value,
                "block_type": BlockType.HARD.value,
                "condition_type": RuleConditionType.CREDIT_SCORE.value,
                "operator": RuleOperator.LT.value,
                "threshold_value": "400",
                "priority": 15,
                "notification_message": "Credit score does not meet minimum requirements."
            },
            {
                "name": "KYC Rejected Block",
                "description": "Hard block for rejected KYC",
                "entity_type": EntityType.RETAILER.value,
                "block_type": BlockType.HARD.value,
                "condition_type": RuleConditionType.KYC_STATUS.value,
                "operator": RuleOperator.EQ.value,
                "threshold_value": KYCStatus.REJECTED.value,
                "priority": 1,
                "notification_message": "KYC verification rejected. Cannot proceed."
            },
            {
                "name": "Supplier KYC Pending Block",
                "description": "Soft block for suppliers with pending KYC",
                "entity_type": EntityType.SUPPLIER.value,
                "block_type": BlockType.SOFT.value,
                "condition_type": RuleConditionType.KYC_STATUS.value,
                "operator": RuleOperator.EQ.value,
                "threshold_value": KYCStatus.PENDING.value,
                "priority": 50,
                "notification_message": "Supplier KYC verification pending."
            }
        ]
        
        created_rules = []
        for rule_data in default_rules:
            existing = db.query(BlockRule).filter(
                BlockRule.tenant_id == tenant_id,
                BlockRule.name == rule_data["name"]
            ).first()
            
            if not existing:
                rule = BlockRuleEngine.create_rule(
                    db=db,
                    tenant_id=tenant_id,
                    created_by=created_by,
                    **rule_data
                )
                created_rules.append(rule)
        
        logger.info(f"Seeded {len(created_rules)} default block rules for tenant {tenant_id}")
        return created_rules
