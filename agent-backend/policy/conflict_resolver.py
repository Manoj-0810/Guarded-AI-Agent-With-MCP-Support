from typing import List, Tuple, Optional
from policy.models import PolicyRule, RuleType

class ConflictResolver:
    def resolve(self, matched_rules: List[PolicyRule]) -> Tuple[str, List[str], Optional[str]]:
        """
        Resolves conflicts among matching rules based on 'most restrictive wins'.
        
        Resolution strategy:
        1. BLOCK beats REQUIRE_APPROVAL beats ALLOW.
        2. Within the same decision type, highest priority number wins.
        3. If same priority, the one with the newest created_at timestamp wins.
        
        Returns:
            Tuple of (decision, list_of_matched_rule_ids, block_reason)
        """
        if not matched_rules:
            return "ALLOW", [], None

        # Helper to sort rules by priority (descending) and created_at (descending)
        def sort_key(rule: PolicyRule):
            # timestamp can be compared directly
            # Higher priority number wins
            return (rule.priority, rule.created_at)

        # Separate rules by their decision type
        block_rules: List[PolicyRule] = []
        approval_rules: List[PolicyRule] = []
        validate_rules: List[PolicyRule] = []
        token_rules: List[PolicyRule] = []
        intent_rules: List[PolicyRule] = []

        for r in matched_rules:
            if r.rule_type == RuleType.BLOCK_TOOL:
                block_rules.append(r)
            elif r.rule_type == RuleType.REQUIRE_APPROVAL:
                approval_rules.append(r)
            elif r.rule_type == RuleType.VALIDATE_INPUT:
                # Validation failures result in BLOCK
                block_rules.append(r)
            elif r.rule_type == RuleType.TOKEN_BUDGET:
                # Budget exceed results in BLOCK
                block_rules.append(r)
            elif r.rule_type == RuleType.INTENT_BLOCK:
                # Intent block results in BLOCK
                block_rules.append(r)

        applied_ids = [r.id for r in matched_rules]

        # 1. Check for BLOCK decisions
        if block_rules:
            # Find the winning block rule
            winning_rule = max(block_rules, key=sort_key)
            reason = f"Blocked by rule: {winning_rule.name} ({winning_rule.description})"
            return "BLOCK", applied_ids, reason

        # 2. Check for REQUIRE_APPROVAL decisions
        if approval_rules:
            # Find the winning approval rule
            winning_rule = max(approval_rules, key=sort_key)
            return "REQUIRE_APPROVAL", applied_ids, None

        # 3. Default to ALLOW
        return "ALLOW", applied_ids, None
