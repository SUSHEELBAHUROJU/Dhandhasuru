"""
In-Memory Event Bus Abstraction

This module provides a simple publish-subscribe event bus that can be easily
replaced with Kafka, RabbitMQ, or any other message broker in production.

To replace with Kafka:
1. Install kafka-python or confluent-kafka
2. Replace InMemoryEventBus with KafkaEventBus implementing the same interface
3. Update the event_bus instance below

Event Topics:
- user.created: When a new user is registered
- kyc.submitted: When KYC documents are submitted
- kyc.completed: When KYC verification is complete
- credit.scored: When credit scoring is done
- credit.approved: When credit limit is approved
- invoice.created: When a new invoice is created
- invoice.due: When an invoice reaches due date
- exposure.reserved: When guarantee exposure is reserved
- exposure.released: When guarantee exposure is released
- guarantee.activated: When guarantee is activated (default)
- payout.initiated: When supplier payout is initiated
- payout.completed: When supplier payout is complete
- loan.requested: When loan conversion is requested
- loan.approved: When NBFC approves loan
- loan.declined: When NBFC declines loan
- payment.received: When payment is received
"""

import asyncio
from typing import Callable, Dict, List, Any
from datetime import datetime
import json
import logging

logger = logging.getLogger(__name__)


class EventPayload:
    def __init__(self, event_name: str, data: Dict[str, Any], timestamp: datetime = None):
        self.event_name = event_name
        self.data = data
        self.timestamp = timestamp or datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_name": self.event_name,
            "data": self.data,
            "timestamp": self.timestamp.isoformat()
        }
    
    def to_json(self) -> str:
        return json.dumps(self.to_dict(), default=str)


class InMemoryEventBus:
    """
    Simple in-memory event bus for local development.
    Maintains strict decoupling between services.
    """
    
    def __init__(self):
        self._subscribers: Dict[str, List[Callable]] = {}
        self._event_history: List[EventPayload] = []
        self._max_history = 1000
    
    def subscribe(self, event_name: str, handler: Callable) -> None:
        """Subscribe a handler to an event topic."""
        if event_name not in self._subscribers:
            self._subscribers[event_name] = []
        self._subscribers[event_name].append(handler)
        logger.info(f"Handler subscribed to event: {event_name}")
    
    def unsubscribe(self, event_name: str, handler: Callable) -> None:
        """Unsubscribe a handler from an event topic."""
        if event_name in self._subscribers:
            self._subscribers[event_name] = [
                h for h in self._subscribers[event_name] if h != handler
            ]
    
    def publish(self, event_name: str, payload: Dict[str, Any]) -> None:
        """Publish an event to all subscribers (synchronous)."""
        event = EventPayload(event_name, payload)
        self._store_event(event)
        
        logger.info(f"Publishing event: {event_name} with payload: {payload}")
        
        if event_name in self._subscribers:
            for handler in self._subscribers[event_name]:
                try:
                    handler(event)
                except Exception as e:
                    logger.error(f"Error in event handler for {event_name}: {e}")
    
    async def publish_async(self, event_name: str, payload: Dict[str, Any]) -> None:
        """Publish an event to all subscribers (asynchronous)."""
        event = EventPayload(event_name, payload)
        self._store_event(event)
        
        logger.info(f"Publishing async event: {event_name} with payload: {payload}")
        
        if event_name in self._subscribers:
            for handler in self._subscribers[event_name]:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(event)
                    else:
                        handler(event)
                except Exception as e:
                    logger.error(f"Error in async event handler for {event_name}: {e}")
    
    def _store_event(self, event: EventPayload) -> None:
        """Store event in history for debugging/replay."""
        self._event_history.append(event)
        if len(self._event_history) > self._max_history:
            self._event_history = self._event_history[-self._max_history:]
    
    def get_event_history(self, event_name: str = None, limit: int = 100) -> List[Dict]:
        """Get event history, optionally filtered by event name."""
        events = self._event_history
        if event_name:
            events = [e for e in events if e.event_name == event_name]
        return [e.to_dict() for e in events[-limit:]]
    
    def clear_history(self) -> None:
        """Clear event history."""
        self._event_history = []
    
    def get_subscribers(self, event_name: str = None) -> Dict[str, int]:
        """Get subscriber counts by event name."""
        if event_name:
            return {event_name: len(self._subscribers.get(event_name, []))}
        return {name: len(handlers) for name, handlers in self._subscribers.items()}


event_bus = InMemoryEventBus()


class EventTopics:
    USER_CREATED = "user.created"
    KYC_SUBMITTED = "kyc.submitted"
    KYC_COMPLETED = "kyc.completed"
    CREDIT_SCORED = "credit.scored"
    CREDIT_APPROVED = "credit.approved"
    CREDIT_LIMIT_CHANGED = "credit.limit_changed"
    DELINQUENCY_RECORDED = "delinquency.recorded"
    DELINQUENCY_RESOLVED = "delinquency.resolved"
    INVOICE_CREATED = "invoice.created"
    INVOICE_DUE = "invoice.due"
    EXPOSURE_RESERVED = "exposure.reserved"
    EXPOSURE_RELEASED = "exposure.released"
    GUARANTEE_ACTIVATED = "guarantee.activated"
    PAYOUT_INITIATED = "payout.initiated"
    PAYOUT_COMPLETED = "payout.completed"
    LOAN_REQUESTED = "loan.requested"
    LOAN_APPROVED = "loan.approved"
    LOAN_DECLINED = "loan.declined"
    PAYMENT_RECEIVED = "payment.received"
    ENTITY_BLOCKED = "entity.blocked"
    ENTITY_UNBLOCKED = "entity.unblocked"
    ENTITY_BLOCK_CHECKED = "entity.block_checked"
