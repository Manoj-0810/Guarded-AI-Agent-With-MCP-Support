from typing import List, Optional
from datetime import datetime
from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from models.policy import PolicyRuleDB
from policy.models import PolicyRule

class PolicyRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_all_rules(self) -> List[PolicyRuleDB]:
        result = await self.db.execute(
            select(PolicyRuleDB).order_by(PolicyRuleDB.priority.desc(), PolicyRuleDB.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_active_rules(self) -> List[PolicyRuleDB]:
        result = await self.db.execute(
            select(PolicyRuleDB)
            .where(PolicyRuleDB.is_active == True)
            .order_by(PolicyRuleDB.priority.desc(), PolicyRuleDB.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_rule(self, rule_id: str) -> Optional[PolicyRuleDB]:
        result = await self.db.execute(select(PolicyRuleDB).where(PolicyRuleDB.id == rule_id))
        return result.scalar_one_or_none()

    async def create_rule(self, rule: PolicyRule) -> PolicyRuleDB:
        db_rule = PolicyRuleDB(
            id=rule.id,
            name=rule.name,
            description=rule.description,
            rule_type=rule.rule_type,
            target_tool=rule.target_tool,
            conditions=rule.conditions,
            priority=rule.priority,
            is_active=rule.is_active,
            created_at=rule.created_at,
            updated_at=rule.updated_at
        )
        self.db.add(db_rule)
        await self.db.commit()
        await self.db.refresh(db_rule)
        return db_rule

    async def update_rule(self, rule_id: str, updates: dict) -> Optional[PolicyRuleDB]:
        db_rule = await self.get_rule(rule_id)
        if not db_rule:
            return None
        
        for key, value in updates.items():
            if hasattr(db_rule, key):
                setattr(db_rule, key, value)
        
        db_rule.updated_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(db_rule)
        return db_rule

    async def delete_rule(self, rule_id: str) -> bool:
        db_rule = await self.get_rule(rule_id)
        if not db_rule:
            return False
        await self.db.delete(db_rule)
        await self.db.commit()
        return True

    async def toggle_rule(self, rule_id: str) -> Optional[PolicyRuleDB]:
        db_rule = await self.get_rule(rule_id)
        if not db_rule:
            return None
        db_rule.is_active = not db_rule.is_active
        db_rule.updated_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(db_rule)
        return db_rule

    async def reorder_rules(self, id_list: List[str]) -> bool:
        """
        Sets priorities based on list order.
        First item gets highest priority (e.g. len(id_list) * 10), decrementing by 10.
        """
        try:
            for idx, r_id in enumerate(id_list):
                new_priority = (len(id_list) - idx) * 10
                await self.db.execute(
                    update(PolicyRuleDB)
                    .where(PolicyRuleDB.id == r_id)
                    .values(priority=new_priority, updated_at=datetime.utcnow())
                )
            await self.db.commit()
            return True
        except Exception:
            await self.db.rollback()
            return False

    async def create_snapshot(self, description: str):
        rules = await self.get_all_rules()
        serialized = [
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
        
        from models.policy import PolicySnapshotDB
        from uuid import uuid4
        snapshot = PolicySnapshotDB(
            id=str(uuid4()),
            description=description,
            rules_json=serialized
        )
        self.db.add(snapshot)
        await self.db.commit()
        await self.db.refresh(snapshot)
        return snapshot

    async def get_snapshots(self):
        from models.policy import PolicySnapshotDB
        result = await self.db.execute(
            select(PolicySnapshotDB).order_by(PolicySnapshotDB.timestamp.desc())
        )
        return list(result.scalars().all())

    async def get_snapshot(self, snapshot_id: str):
        from models.policy import PolicySnapshotDB
        result = await self.db.execute(
            select(PolicySnapshotDB).where(PolicySnapshotDB.id == snapshot_id)
        )
        return result.scalar_one_or_none()

    async def restore_snapshot(self, snapshot_id: str) -> bool:
        snapshot = await self.get_snapshot(snapshot_id)
        if not snapshot:
            return False
        
        # 1. Delete all current rules
        await self.db.execute(delete(PolicyRuleDB))
        
        # 2. Re-create rules from rules_json
        for r in snapshot.rules_json:
            db_rule = PolicyRuleDB(
                id=r["id"],
                name=r["name"],
                description=r["description"],
                rule_type=r["rule_type"],
                target_tool=r["target_tool"],
                conditions=r["conditions"],
                priority=r["priority"],
                is_active=r["is_active"],
                agent_id=r.get("agent_id")
            )
            self.db.add(db_rule)
            
        await self.db.commit()
        return True
