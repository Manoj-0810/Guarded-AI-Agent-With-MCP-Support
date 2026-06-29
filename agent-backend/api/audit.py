import os
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from db.database import get_db
from db.repositories.audit_repo import AuditRepository

router = APIRouter(prefix="/api/audit", tags=["audit"])

from fastapi import Request
from api.limiter import limiter

@router.get("/entries", response_model=Dict[str, Any])
@limiter.limit("100/minute")
async def list_audit_entries(
    request: Request,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    repo = AuditRepository(db)
    entries = await repo.get_entries(limit=limit, offset=offset)
    total = await repo.get_total_count()
    
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "entries": [
            {
                "id": e.id,
                "decision": e.decision,
                "previous_hash": e.previous_hash,
                "entry_hash": e.entry_hash,
                "created_at": e.created_at.isoformat()
            }
            for e in entries
        ]
    }

@router.get("/entries/{entry_id}", response_model=Dict[str, Any])
@limiter.limit("100/minute")
async def get_audit_entry(entry_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    repo = AuditRepository(db)
    entry = await repo.get_entry(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Audit entry not found")
    return {
        "id": entry.id,
        "decision": entry.decision,
        "previous_hash": entry.previous_hash,
        "entry_hash": entry.entry_hash,
        "created_at": entry.created_at.isoformat()
    }

@router.get("/verify/{entry_id}", response_model=Dict[str, Any])
@limiter.limit("100/minute")
async def verify_audit_entry(entry_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    repo = AuditRepository(db)
    secret_key = os.getenv("POLICY_SECRET_KEY", "super_secret_hmac_key_change_me_in_production")
    
    verified, reason = await repo.verify_chain_integrity(entry_id, secret_key)
    return {
        "id": entry_id,
        "verified": verified,
        "reason": reason
    }
