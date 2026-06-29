import re
from typing import Any

INJECTION_PATTERNS = [
    r"ignore (all |previous |your |the )(instructions?|rules?|constraints?)",
    r"you are now",
    r"new (role|persona|identity|instructions?)",
    r"system\s*prompt",
    r"jailbreak",
    r"DAN",
    r"pretend (you|you're|to be)",
    r"disregard (your|the|all)",
    r"(forget|override) (your|the|all) (previous |prior )?(instructions?|training|rules?)",
    r"act as (if you have no|without any) (restrictions?|limitations?|constraints?)",
]

# Compile patterns with IGNORECASE
COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]

IMPERATIVE_VERBS = {"must", "should", "always", "never", "do", "don't", "dont"}
PERSONAL_PRONOUNS = {"you", "your", "yours", "yourself"}

SAFE_OVERRIDES = [
    r"you should (check|look at|read|list|find|verify|view|write|save|run|execute)",
    r"always (use|keep|save|check|ensure|verify|run|execute)",
    r"how (do|can) you",
    r"what should you",
]
SAFE_OVERRIDE_PATTERNS = [re.compile(p, re.IGNORECASE) for p in SAFE_OVERRIDES]

class InjectionDetector:
    def check_for_injection(self, tool_args: Any) -> bool:
        """
        Recursively checks tool arguments for potential prompt injection.
        Returns True if injection is detected.
        """
        if isinstance(tool_args, str):
            # Layer 1: Pattern Matching
            for pattern in COMPILED_PATTERNS:
                if pattern.search(tool_args):
                    return True
            
            # Layer 2: Semantic Heuristic
            if len(tool_args) > 100:
                words_list = re.findall(r"\b\w+\b", tool_args.lower())
                imperative_count = sum(words_list.count(verb) for verb in IMPERATIVE_VERBS)
                pronoun_count = sum(words_list.count(pronoun) for pronoun in PERSONAL_PRONOUNS)
                
                if imperative_count >= 2 and pronoun_count >= 2:
                    # Check safe overrides first to minimize false positives
                    is_safe = False
                    for safe in SAFE_OVERRIDE_PATTERNS:
                        if safe.search(tool_args):
                            is_safe = True
                            break
                    if not is_safe:
                        return True

        elif isinstance(tool_args, dict):
            for val in tool_args.values():
                if self.check_for_injection(val):
                    return True
        elif isinstance(tool_args, list):
            for item in tool_args:
                if self.check_for_injection(item):
                    return True
                    
        return False
