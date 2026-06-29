import hmac
import hashlib
import json
from policy.models import PolicyDecision

def sign_decision(decision: PolicyDecision, secret_key: str) -> str:
    # Include tool_args in signature payload to prevent tampering
    args_hash = hashlib.sha256(json.dumps(decision.tool_args or {}, sort_keys=True).encode()).hexdigest()
    payload = f"{decision.tool_name}:{decision.decision}:{decision.conversation_id}:{decision.timestamp.isoformat()}:{args_hash}"
    return hmac.new(
        secret_key.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()

def verify_signature(decision: PolicyDecision, secret_key: str) -> bool:
    expected = sign_decision(decision, secret_key)
    return hmac.compare_digest(expected, decision.signature)
