from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Body, Request
from redis.asyncio import Redis

from api.policy import get_redis
from services.approval_service import ApprovalService
from api.ws import manager
from api.limiter import limiter

router = APIRouter(prefix="/api/approvals", tags=["approvals"])

def get_approval_service(redis: Redis = Depends(get_redis)) -> ApprovalService:
    return ApprovalService(redis)

@router.get("/pending", response_model=List[Dict[str, Any]])
@limiter.limit("100/minute")
async def list_pending_approvals(request: Request, service: ApprovalService = Depends(get_approval_service)):
    pending = await service.get_pending_requests()
    return [
        {
            "id": r.id,
            "conversation_id": r.conversation_id,
            "tool_name": r.tool_name,
            "tool_args": r.tool_args,
            "created_at": r.created_at.isoformat(),
            "expires_at": r.expires_at.isoformat(),
            "status": r.status
        }
        for r in pending
    ]

@router.post("/{request_id}/decide", response_model=Dict[str, Any])
@limiter.limit("20/minute")
async def decide_approval(
    request_id: str,
    request: Request,
    approved: bool = Body(..., embed=True),
    decided_by: str = Body("human", embed=True),
    service: ApprovalService = Depends(get_approval_service)
):
    req = await service.decide(request_id, approved, decided_by)
    if not req:
        raise HTTPException(status_code=404, detail="Approval request not found")
        
    # Broadcast to websocket
    await manager.broadcast({
        "event": "approval_decided",
        "request_id": request_id,
        "approved": approved,
        "decided_by": decided_by
    })
    
    return {"success": True, "status": req.status}
