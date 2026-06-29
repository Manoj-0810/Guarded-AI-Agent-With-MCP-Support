import json
import logging
import asyncio
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any, Callable, Coroutine
from redis.asyncio import Redis
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

class ApprovalRequest(BaseModel):
    id: str
    conversation_id: str
    tool_name: str
    tool_args: Dict[str, Any]
    created_at: datetime
    expires_at: datetime
    status: str = "pending" # pending, approved, denied, expired
    decided_by: Optional[str] = None
    decided_at: Optional[datetime] = None

class ApprovalService:
    default_timeout_seconds: int = 60

    def __init__(self, redis: Redis):
        self.redis = redis

    def _get_key(self, request_id: str) -> str:
        return f"approval_request:{request_id}"

    async def create_request(
        self,
        request_id: str,
        conversation_id: str,
        tool_name: str,
        tool_args: Dict[str, Any],
        timeout_seconds: int = 60
    ) -> ApprovalRequest:
        now = datetime.now(timezone.utc)
        expires = now + timedelta(seconds=timeout_seconds)
        
        req = ApprovalRequest(
            id=request_id,
            conversation_id=conversation_id,
            tool_name=tool_name,
            tool_args=tool_args,
            created_at=now,
            expires_at=expires,
            status="pending"
        )
        
        # Store in Redis with TTL. We set TTL slightly longer than timeout so we can keep expired entries for query/history
        key = self._get_key(request_id)
        # Convert datetime to string in dump
        await self.redis.setex(key, timeout_seconds + 300, req.model_dump_json())
        
        # Add to pending set
        await self.redis.sadd("approvals:pending", request_id)
        
        logger.info(f"Created approval request {request_id} for {tool_name}")
        return req

    async def get_request(self, request_id: str) -> Optional[ApprovalRequest]:
        key = self._get_key(request_id)
        data = await self.redis.get(key)
        if not data:
            return None
        return ApprovalRequest.model_validate_json(data)

    async def get_pending_requests(self) -> List[ApprovalRequest]:
        request_ids = await self.redis.smembers("approvals:pending")
        pending = []
        now = datetime.now(timezone.utc)
        
        for r_id in request_ids:
            if isinstance(r_id, bytes):
                r_id = r_id.decode()
            
            req = await self.get_request(r_id)
            if not req:
                # Cleanup if missing
                await self.redis.srem("approvals:pending", r_id)
                continue
                
            if req.status == "pending" and now > req.expires_at:
                # Mark as expired
                req.status = "expired"
                await self.redis.setex(self._get_key(r_id), 300, req.model_dump_json())
                await self.redis.srem("approvals:pending", r_id)
            
            if req.status == "pending":
                pending.append(req)
                
        return pending

    async def decide(self, request_id: str, approved: bool, decided_by: str) -> Optional[ApprovalRequest]:
        req = await self.get_request(request_id)
        if not req or req.status != "pending":
            return req

        req.status = "approved" if approved else "denied"
        req.decided_by = decided_by
        req.decided_at = datetime.now(timezone.utc)

        # Update in Redis
        key = self._get_key(request_id)
        await self.redis.setex(key, 300, req.model_dump_json())
        
        # Remove from pending set
        await self.redis.srem("approvals:pending", request_id)
        
        logger.info(f"Approval request {request_id} decided: {req.status} by {decided_by}")
        return req

    async def wait_for_decision(
        self,
        request_id: str,
        disconnect_check: Optional[Callable[[], Coroutine[None, None, bool]]] = None
    ) -> bool:
        """
        Polls Redis every 0.5s up to expiry.
        Returns True if approved, False if denied or expired.
        """
        req = await self.get_request(request_id)
        if not req:
            return False

        while True:
            if disconnect_check:
                try:
                    if await disconnect_check():
                        logger.info(f"Client disconnected while waiting for approval {request_id}. Aborting.")
                        await self.decide(request_id, approved=False, decided_by="CLIENT_DISCONNECTED")
                        return False
                except Exception as e:
                    logger.warning(f"Error checking client disconnect in wait_for_decision: {e}")

            # Refresh status
            req = await self.get_request(request_id)
            if not req:
                return False

            if req.status == "approved":
                return True
            elif req.status in ("denied", "expired"):
                return False

            now = datetime.now(timezone.utc)
            if now > req.expires_at:
                # Auto-deny / expire
                await self.decide(request_id, approved=False, decided_by="SYSTEM_TIMEOUT")
                return False

            await asyncio.sleep(0.5)
