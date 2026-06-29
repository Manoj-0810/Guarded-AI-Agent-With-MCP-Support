from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Body, Request
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis
from pydantic import BaseModel

from db.database import get_db
from db.repositories.policy_repo import PolicyRepository
from policy.models import PolicyRule
from services.pubsub_service import publish_policy_update
from api.deps import require_admin_key
from api.limiter import limiter

router = APIRouter(prefix="/api/policy", tags=["policy"], dependencies=[Depends(require_admin_key)])

def get_redis(request: Request) -> Redis:
    return request.app.state.redis

def get_policy_engine(request: Request):
    return request.app.state.policy_engine

@router.get("/rules", response_model=List[Dict[str, Any]])
@limiter.limit("100/minute")
async def list_rules(request: Request, db: AsyncSession = Depends(get_db)):
    repo = PolicyRepository(db)
    rules = await repo.get_all_rules()
    return [
        {
            "id": r.id,
            "name": r.name,
            "description": r.description,
            "rule_type": r.rule_type,
            "target_tool": r.target_tool,
            "conditions": r.conditions,
            "priority": r.priority,
            "is_active": r.is_active,
            "agent_id": r.agent_id,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None
        }
        for r in rules
    ]

@router.post("/rules", response_model=Dict[str, Any])
@limiter.limit("10/minute")
async def create_rule(
    request: Request,
    rule_data: Dict[str, Any],
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis)
):
    try:
        rule = PolicyRule(**rule_data)
        repo = PolicyRepository(db)
        created = await repo.create_rule(rule)
        
        # Create Snapshot
        await repo.create_snapshot(f"Created rule '{rule.name}'")
        
        # Publish update
        await publish_policy_update(redis, {"event": "policy_updated", "rule_id": created.id})
        
        return {"success": True, "rule_id": created.id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/rules/{rule_id}", response_model=Dict[str, Any])
@limiter.limit("20/minute")
async def update_rule(
    rule_id: str,
    request: Request,
    updates: Dict[str, Any],
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis)
):
    repo = PolicyRepository(db)
    updated = await repo.update_rule(rule_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Rule not found")
        
    # Create Snapshot
    await repo.create_snapshot(f"Updated rule '{updated.name}'")
        
    await publish_policy_update(redis, {"event": "policy_updated", "rule_id": rule_id})
    return {"success": True, "rule_id": rule_id}

@router.delete("/rules/{rule_id}", response_model=Dict[str, Any])
@limiter.limit("20/minute")
async def delete_rule(
    rule_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis)
):
    repo = PolicyRepository(db)
    rule = await repo.get_rule(rule_id)
    name = rule.name if rule else rule_id
    success = await repo.delete_rule(rule_id)
    if not success:
        raise HTTPException(status_code=404, detail="Rule not found")
        
    # Create Snapshot
    await repo.create_snapshot(f"Deleted rule '{name}'")
        
    await publish_policy_update(redis, {"event": "policy_updated", "rule_id": rule_id})
    return {"success": True}

@router.patch("/rules/{rule_id}/toggle", response_model=Dict[str, Any])
@limiter.limit("20/minute")
async def toggle_rule(
    rule_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis)
):
    repo = PolicyRepository(db)
    updated = await repo.toggle_rule(rule_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Rule not found")
        
    state_str = "enabled" if updated.is_active else "disabled"
    # Create Snapshot
    await repo.create_snapshot(f"Toggled rule '{updated.name}' to {state_str}")
        
    await publish_policy_update(redis, {"event": "policy_updated", "rule_id": rule_id})
    return {"success": True, "is_active": updated.is_active}

@router.put("/rules/reorder", response_model=Dict[str, Any])
@limiter.limit("20/minute")
async def reorder_rules(
    request: Request,
    id_list: List[str] = Body(..., embed=True),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis)
):
    repo = PolicyRepository(db)
    success = await repo.reorder_rules(id_list)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to reorder rules")
        
    # Create Snapshot
    await repo.create_snapshot("Reordered rules priority")
        
    await publish_policy_update(redis, {"event": "policy_updated"})
    return {"success": True}

@router.get("/hash", response_model=Dict[str, str])
@limiter.limit("100/minute")
async def get_rules_hash(request: Request, engine = Depends(get_policy_engine)):
    return {"hash": engine.get_rules_hash()}

class PolicySimulationRequest(BaseModel):
    tool_name: str
    tool_args: Dict[str, Any]
    token_count: int = 0
    message_history: List[Dict[str, Any]] = []
    agent_id: Optional[str] = None

@router.post("/simulate", response_model=Dict[str, Any])
@limiter.limit("50/minute")
async def simulate_policy(
    request: Request,
    req: PolicySimulationRequest,
    engine = Depends(get_policy_engine)
):
    # Call public simulate method instead of accessing engine internals directly
    return engine.simulate(
        tool_name=req.tool_name,
        tool_args=req.tool_args,
        message_history=req.message_history,
        token_count=req.token_count,
        agent_id=req.agent_id
    )

@router.get("/snapshots", response_model=List[Dict[str, Any]])
@limiter.limit("50/minute")
async def list_snapshots(request: Request, db: AsyncSession = Depends(get_db)):
    repo = PolicyRepository(db)
    snapshots = await repo.get_snapshots()
    return [
        {
            "id": s.id,
            "timestamp": s.timestamp.isoformat(),
            "description": s.description,
            "rules_count": len(s.rules_json)
        }
        for s in snapshots
    ]

@router.post("/snapshots/{snapshot_id}/restore", response_model=Dict[str, Any])
@limiter.limit("10/minute")
async def restore_snapshot(
    snapshot_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis)
):
    repo = PolicyRepository(db)
    success = await repo.restore_snapshot(snapshot_id)
    if not success:
        raise HTTPException(status_code=404, detail="Snapshot not found")
        
    await publish_policy_update(redis, {"event": "policy_updated"})
    return {"success": True}
