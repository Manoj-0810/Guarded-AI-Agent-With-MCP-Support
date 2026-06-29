from datetime import datetime
from enum import Enum
from typing import Literal, Optional, List, Dict, Any
from uuid import uuid4
from pydantic import BaseModel, Field

class RuleType(str, Enum):
    BLOCK_TOOL = "BLOCK_TOOL"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
    VALIDATE_INPUT = "VALIDATE_INPUT"
    TOKEN_BUDGET = "TOKEN_BUDGET"
    INTENT_BLOCK = "INTENT_BLOCK"

class PolicyRule(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    description: str
    rule_type: RuleType
    target_tool: Optional[str] = None       # None = applies to all tools
    conditions: Dict[str, Any] = Field(default_factory=dict) # type-specific conditions
    priority: int = 100           # Higher = evaluated first
    is_active: bool = True
    agent_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class PolicyDecision(BaseModel):
    decision: Literal["ALLOW", "BLOCK", "REQUIRE_APPROVAL"]
    tool_name: str
    tool_args: Dict[str, Any]
    conversation_id: str
    applied_rules: List[str] = Field(default_factory=list)      # Rule IDs that matched
    block_reason: Optional[str] = None
    requires_approval_id: Optional[str] = None
    token_count: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    signature: str = ""                # HMAC-SHA256 of decision — tamper evident
    rules_hash: str = ""               # Policy state hash at decision time

class AuditEntry(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    decision: PolicyDecision
    previous_hash: str            # Hash of previous audit entry — chain!
    entry_hash: str               # SHA256(previous_hash + decision_json)
    created_at: datetime = Field(default_factory=datetime.utcnow)
