from sqlalchemy import Column, String, Integer, Boolean, JSON, DateTime, text, TIMESTAMP
from db.database import Base

class PolicyRuleDB(Base):
    __tablename__ = "policy_rules"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    rule_type = Column(String, nullable=False)
    target_tool = Column(String, nullable=True)
    conditions = Column(JSON, nullable=False, server_default="{}")
    priority = Column(Integer, nullable=False, default=100)
    is_active = Column(Boolean, nullable=False, default=True)
    agent_id = Column(String, nullable=True, index=True)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"))
    updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"))

class PolicySnapshotDB(Base):
    __tablename__ = "policy_snapshots"

    id = Column(String, primary_key=True, index=True)
    timestamp = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"))
    description = Column(String, nullable=True)
    rules_json = Column(JSON, nullable=False)
