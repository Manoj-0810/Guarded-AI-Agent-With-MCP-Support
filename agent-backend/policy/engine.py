import hashlib
import json
import logging
from datetime import datetime
from uuid import uuid4
from typing import List, Dict, Any, Optional
from sqlalchemy import text

from policy.models import PolicyRule, PolicyDecision, RuleType
from policy.evaluator import PolicyEvaluator
from policy.conflict_resolver import ConflictResolver
from policy.injection_detector import InjectionDetector
from policy.signer import sign_decision

logger = logging.getLogger(__name__)

class PolicyEngine:
    """
    Self-contained policy evaluation module.
    The seam between what the model wants to do and what the system permits.
    
    This is the heart of the system. Every other component defers to this.
    """
    
    def __init__(self, session_factory, redis_client, secret_key: str):
        self._rules: List[PolicyRule] = []
        self._rules_hash: str = ""
        self._session_factory = session_factory
        self._redis = redis_client
        self._secret_key = secret_key
        self._evaluator = PolicyEvaluator()
        self._resolver = ConflictResolver()
        self._injection_detector = InjectionDetector()
        
        # Initialize hash
        self._update_rules_hash()

    def _update_rules_hash(self) -> None:
        """Computes the SHA256 of the current active rule set."""
        if not self._rules:
            self._rules_hash = hashlib.sha256(b"empty_ruleset").hexdigest()
            return
        
        # Sort rules by ID for stable serialization
        sorted_rules = sorted(self._rules, key=lambda r: r.id)
        # Concatenate JSON representations
        serialized = "".join([r.model_dump_json() for r in sorted_rules])
        self._rules_hash = hashlib.sha256(serialized.encode()).hexdigest()

    async def reload_rules(self) -> None:
        """Hot-reload rules from DB. Called on Redis pub/sub update."""
        try:
            # We can execute a raw SQL select if we don't import models
            # In case the database session factory is not set or None (e.g. in tests)
            if self._session_factory is None:
                logger.warning("DB session factory not available, skipping rules reload.")
                return

            query = text("""
                SELECT id, name, description, rule_type, target_tool, conditions, priority, is_active, created_at, updated_at, agent_id
                FROM policy_rules
                WHERE is_active = true
                ORDER BY priority DESC
            """)
            
            async with self._session_factory() as db:
                result = await db.execute(query)
                rows = result.fetchall()
            
            loaded_rules = []
            for row in rows:
                # Check if conditions is string (or dict)
                conds = row[5]
                if isinstance(conds, str):
                    try:
                        conds = json.loads(conds)
                    except Exception:
                        conds = {}
                
                rule = PolicyRule(
                    id=str(row[0]),
                    name=row[1],
                    description=row[2],
                    rule_type=row[3],
                    target_tool=row[4],
                    conditions=conds or {},
                    priority=row[6],
                    is_active=row[7],
                    created_at=row[8],
                    updated_at=row[9],
                    agent_id=row[10]
                )
                loaded_rules.append(rule)
            
            self._rules = loaded_rules
            self._update_rules_hash()
            logger.info(f"Rules reloaded successfully. Total active rules: {len(self._rules)}, hash: {self._rules_hash}")
        except Exception as e:
            logger.error(f"Error reloading rules: {e}", exc_info=True)

    def get_rules_hash(self) -> str:
        """SHA256 of current rule set. Frontend can use to detect staleness."""
        return self._rules_hash

    async def evaluate(
        self,
        tool_name: str,
        tool_args: dict,
        conversation_id: str,
        message_history: list[dict],
        token_count: int,
        agent_id: Optional[str] = None
    ) -> PolicyDecision:
        """
        Evaluate a tool call against all active policy rules.
        Returns a cryptographically signed PolicyDecision.
        Never raises — always returns a decision.
        """
        try:
            # 1. Prompt Injection Detection (Layer 1 + Layer 2)
            if self._injection_detector.check_for_injection(tool_args):
                try:
                    from services.metrics import INJECTION_DETECTIONS_TOTAL
                    INJECTION_DETECTIONS_TOTAL.labels(
                        tool_name=tool_name,
                        agent_id=agent_id or "global"
                    ).inc()
                except Exception as me:
                    logger.error(f"Error incrementing prompt injection metric: {me}")

                decision = PolicyDecision(
                    decision="BLOCK",
                    tool_name=tool_name,
                    tool_args=tool_args,
                    conversation_id=conversation_id,
                    applied_rules=["injection"],
                    block_reason="PROMPT_INJECTION_DETECTED",
                    token_count=token_count,
                    timestamp=datetime.utcnow(),
                    rules_hash=self._rules_hash
                )
                decision.signature = sign_decision(decision, self._secret_key)
                return decision

            # 2. Filter active rules by agent_id (rules match if rule is global (None) or matches conversation agent_id)
            rules_to_check = [
                r for r in self._rules
                if r.agent_id is None or r.agent_id == agent_id
            ]

            # 3. Evaluate matching rules
            matched_rules: List[PolicyRule] = []
            for rule in rules_to_check:
                if self._evaluator.evaluate_rule(
                    rule=rule,
                    tool_name=tool_name,
                    tool_args=tool_args,
                    message_history=message_history,
                    token_count=token_count
                ):
                    matched_rules.append(rule)

            # 4. Conflict Resolution
            decision_type, applied_ids, block_reason = self._resolver.resolve(matched_rules)

            approval_id = None
            if decision_type == "REQUIRE_APPROVAL":
                approval_id = str(uuid4())

            decision = PolicyDecision(
                decision=decision_type,
                tool_name=tool_name,
                tool_args=tool_args,
                conversation_id=conversation_id,
                applied_rules=applied_ids,
                block_reason=block_reason,
                requires_approval_id=approval_id,
                token_count=token_count,
                timestamp=datetime.utcnow(),
                rules_hash=self._rules_hash
            )
            decision.signature = sign_decision(decision, self._secret_key)
            return decision

        except Exception as e:
            logger.error(f"Error during policy evaluation: {e}", exc_info=True)
            # Safe fallback decision (BLOCK) to prevent open-failure security vulnerabilities
            fallback_decision = PolicyDecision(
                decision="BLOCK",
                tool_name=tool_name,
                tool_args=tool_args,
                conversation_id=conversation_id,
                applied_rules=[],
                block_reason=f"INTERNAL_EVALUATION_ERROR: {str(e)}",
                token_count=token_count,
                timestamp=datetime.utcnow(),
                rules_hash=self._rules_hash
            )
            fallback_decision.signature = sign_decision(fallback_decision, self._secret_key)
            return fallback_decision

    def simulate(
        self,
        tool_name: str,
        tool_args: dict,
        message_history: List[dict],
        token_count: int,
        agent_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Evaluate a dry-run of a tool call against all active policy rules.
        Returns a dictionary detailing the resolution.
        """
        # 1. Prompt Injection Detection (Layer 1 + Layer 2)
        if self._injection_detector.check_for_injection(tool_args):
            return {
                "decision": "BLOCK",
                "block_reason": "PROMPT_INJECTION_DETECTED",
                "matched_rules": [
                    {
                        "id": "injection",
                        "name": "Prompt Injection Detector",
                        "rule_type": "INTENT_BLOCK",
                        "priority": 1000,
                        "description": "System-wide prompt injection detector"
                    }
                ],
                "applied_rule_ids": ["injection"]
            }

        # 2. Filter active rules by agent_id
        rules_to_check = [
            r for r in self._rules
            if r.agent_id is None or r.agent_id == agent_id
        ]

        # 3. Evaluate matching rules
        matched_rules = []
        for rule in rules_to_check:
            if self._evaluator.evaluate_rule(
                rule=rule,
                tool_name=tool_name,
                tool_args=tool_args,
                message_history=message_history,
                token_count=token_count
            ):
                matched_rules.append(rule)

        decision_type, applied_ids, block_reason = self._resolver.resolve(matched_rules)

        serialized_matched = [
            {
                "id": r.id,
                "name": r.name,
                "rule_type": r.rule_type,
                "priority": r.priority,
                "description": r.description
            }
            for r in matched_rules
        ]

        return {
            "decision": decision_type,
            "block_reason": block_reason,
            "matched_rules": serialized_matched,
            "applied_rule_ids": applied_ids
        }
