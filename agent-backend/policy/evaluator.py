import re
from typing import Dict, Any, List, Optional
from policy.models import PolicyRule, RuleType

class PolicyEvaluator:
    def evaluate_rule(
        self,
        rule: PolicyRule,
        tool_name: str,
        tool_args: Dict[str, Any],
        message_history: List[Dict[str, Any]],
        token_count: int
    ) -> bool:
        """
        Evaluates if a single rule matches the tool call context.
        Returns True if the rule is active and matches the conditions.
        """
        if not rule.is_active:
            return False

        # If target_tool is specified, it must match.
        if rule.target_tool is not None and rule.target_tool != tool_name:
            # Check prefix matching as well if tool has prefix: server_name__tool_name
            # Wait, the prompt says: "Prefix tools with server name to avoid collisions: context7__resolve-library-id, vault__vault_read_file"
            # So if target_tool is "vault_read_file" and tool_name is "vault__vault_read_file", we can match them if they are equal or if target_tool is a suffix.
            # Let's support both exact match and suffix match for flexibility!
            is_match = False
            if "__" in tool_name:
                parts = tool_name.split("__", 1)
                if parts[1] == rule.target_tool:
                    is_match = True
            if not is_match:
                return False

        if rule.rule_type == RuleType.BLOCK_TOOL:
            # BLOCK_TOOL applies if tool name matches (checked above)
            return True

        elif rule.rule_type == RuleType.REQUIRE_APPROVAL:
            # REQUIRE_APPROVAL applies if tool name matches (checked above)
            return True

        elif rule.rule_type == RuleType.VALIDATE_INPUT:
            # Conditions structure: {"parameter_rules": [{"parameter": "path", "regex": "...", "starts_with": "..."}]}
            rules = rule.conditions.get("parameter_rules", [])
            if not rules and "parameter" in rule.conditions:
                # Fallback if conditions is flat
                rules = [rule.conditions]

            for item in rules:
                param_name = item.get("parameter")
                if not param_name:
                    continue
                
                # Retrieve from tool_args
                val = tool_args.get(param_name)
                if val is None:
                    # check recursively or skip
                    continue
                
                # Check starts_with
                starts_with = item.get("starts_with")
                if starts_with and isinstance(val, str):
                    if not val.startswith(starts_with):
                        return True # Matches validation failure (so rule is triggered)

                # Check regex
                regex_pattern = item.get("regex")
                if regex_pattern and isinstance(val, str):
                    try:
                        if not re.search(regex_pattern, val):
                            return True # Matches validation failure (so rule is triggered)
                    except Exception:
                        pass
            return False

        elif rule.rule_type == RuleType.TOKEN_BUDGET:
            # Conditions: {"max_tokens": 5000}
            max_tokens = rule.conditions.get("max_tokens")
            if max_tokens is not None:
                return token_count > int(max_tokens)
            return False

        elif rule.rule_type == RuleType.INTENT_BLOCK:
            # Conditions: {"keywords": ["hack", "steal"]}
            keywords = rule.conditions.get("keywords", [])
            if not keywords:
                return False
            
            # Combine content of all messages in history
            combined_history = ""
            for msg in message_history:
                content = msg.get("content") or ""
                if isinstance(content, str):
                    combined_history += " " + content.lower()
                elif isinstance(content, list):
                    # handle content block list if any
                    for part in content:
                        if isinstance(part, dict) and "text" in part:
                            combined_history += " " + part["text"].lower()

            for kw in keywords:
                if re.search(r'\b' + re.escape(kw.lower()) + r'\b', combined_history):
                    return True
            return False

        return False
