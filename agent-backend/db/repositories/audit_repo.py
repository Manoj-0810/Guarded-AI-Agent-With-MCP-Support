import hashlib
import json
import logging
from uuid import uuid4
from datetime import datetime
from typing import List, Optional, Tuple
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from models.audit import AuditEntryDB
from policy.models import PolicyDecision
from policy.signer import verify_signature

logger = logging.getLogger(__name__)

class AuditRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_entries(self, limit: int = 50, offset: int = 0) -> List[AuditEntryDB]:
        result = await self.db.execute(
            select(AuditEntryDB)
            .order_by(AuditEntryDB.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get_entry(self, entry_id: str) -> Optional[AuditEntryDB]:
        result = await self.db.execute(select(AuditEntryDB).where(AuditEntryDB.id == entry_id))
        return result.scalar_one_or_none()

    async def get_total_count(self) -> int:
        result = await self.db.execute(select(func.count(AuditEntryDB.id)))
        return result.scalar() or 0

    async def create_audit_entry(self, decision: PolicyDecision) -> AuditEntryDB:
        try:
            # 1. Fetch previous entry
            result = await self.db.execute(
                select(AuditEntryDB)
                .order_by(AuditEntryDB.created_at.desc())
                .limit(1)
                .with_for_update()
            )
            prev = result.scalar_one_or_none()
            
            if prev:
                prev_hash = prev.entry_hash
            else:
                prev_hash = "0" * 64
                
            # 2. Serialize decision
            decision_json = decision.model_dump_json()
            
            # 3. Calculate entry_hash
            hasher = hashlib.sha256()
            hasher.update(prev_hash.encode())
            hasher.update(decision_json.encode())
            entry_hash = hasher.hexdigest()
            
            # 4. Save to DB
            db_entry = AuditEntryDB(
                id=str(uuid4()),
                decision=json.loads(decision.model_dump_json()),
                previous_hash=prev_hash,
                entry_hash=entry_hash,
                created_at=datetime.utcnow()
            )
            self.db.add(db_entry)
            await self.db.commit()
            await self.db.refresh(db_entry)
            return db_entry
        except Exception as e:
            logger.error(f"EXCEPTION inside create_audit_entry: {e}", exc_info=True)
            raise e

    async def verify_chain_integrity(self, entry_id: str, secret_key: str) -> Tuple[bool, str]:
        """
        Verifies:
        1. HMAC signature of this specific entry's decision.
        2. Recalculated entry_hash equals the saved entry_hash.
        3. previous_hash matches the preceding block's entry_hash (if it exists).
        """
        entry = await self.get_entry(entry_id)
        if not entry:
            return False, "Entry not found"

        # 1. Re-validate signature
        try:
            decision_data = entry.decision
            # Reconstruct Pydantic PolicyDecision
            decision = PolicyDecision(**decision_data)
            if not verify_signature(decision, secret_key):
                return False, "Signature verification failed. Decision payload tampered!"
        except Exception as e:
            return False, f"Failed to verify signature: {e}"

        # 2. Re-validate entry hash
        decision_json = decision.model_dump_json()
        hasher = hashlib.sha256()
        hasher.update(entry.previous_hash.encode())
        hasher.update(decision_json.encode())
        recalculated_hash = hasher.hexdigest()

        if recalculated_hash != entry.entry_hash:
            return False, f"Hash mismatch. Expected {entry.entry_hash}, calculated {recalculated_hash}"

        # 3. Verify link to previous if it exists
        if entry.previous_hash != "0" * 64:
            prev_result = await self.db.execute(
                select(AuditEntryDB).where(AuditEntryDB.entry_hash == entry.previous_hash)
            )
            prev_entry = prev_result.scalar_one_or_none()
            if not prev_entry:
                return False, f"Preceding log entry with hash {entry.previous_hash} is missing! Chain broken."
        
        return True, "Integrity verified. Logs are intact and unmodified."
