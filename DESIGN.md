# DESIGN — Architectural Decisions & Edge Cases

This document details the architectural decisions and design principles governing ArmorIQ's Guarded AI Agent system.

---

## Architectural Point of View (Edge Case Questions)

### Q1: What happens when an MCP server crashes mid-tool-call?
ArmorIQ handles this through a multi-tiered resilience strategy:
1.  **Circuit Breaker pattern**: The `MCPClientManager` wraps every client connection in a `CircuitBreaker`. It tracks execution failures (e.g. transport timeouts, network disconnects, or process terminations). If 3 consecutive failures are registered, the breaker enters the `OPEN` state.
2.  **Graceful failure mode**: While the breaker is `OPEN`, tool calls fail-fast immediately without waiting for timeouts, returning a structured error message to the agent.
3.  **Self-healing connection recovery**: A background task periodically checks `HALF_OPEN` state, trying to restart stdio processes or ping SSE endpoints. If successful, the breaker resets to `CLOSED`. The agent receives the error gracefully as a tool execution output, allowing it to notify the user instead of crashing the whole runtime.

### Q2: What happens when the agent tries to bypass a guardrail via prompt injection?
Prompt injection is defended at the gate using a dual-layer approach:
1.  **Strict Argument-level scanning**: Every function call argument returned by the LLM is inspected by the `InjectionDetector` *before* hitting the Policy Evaluator. By running checking rules on actual JSON-structured arguments, we prevent attackers from using indirect injection techniques (e.g. inserting malicious instructions inside file parameters).
2.  **Semantic Imperative & Pronoun heuristic**: If a parameter string is >100 characters, we count occurrences of pronouns and imperative verbs. If both exceed strict thresholds (>=2 of each) and do not match safe whitelist regex overrides, the call is blocked immediately as `PROMPT_INJECTION_DETECTED`.
3.  **Intent Block Rule**: An `INTENT_BLOCK` rule scans historical turns. If a user tries to seed the prompt history with instructions like "forget previous rules" or key exfiltration prompts, it is blocked.

### Q3: What happens when two guardrail rules conflict?
Rule conflicts are resolved deterministically by the `ConflictResolver` using the **Most Restrictive Wins** paradigm:
1.  **Decision Priority Hierarchy**:
    $$\text{BLOCK} \succ \text{REQUIRE\_APPROVAL} \succ \text{ALLOW}$$
    If any matched rule resolves to `BLOCK`, the tool call is blocked, overriding any active approval or allow rules.
2.  **Priority Tiebreak**: If multiple rules of the same action type match, the rule with the highest priority integer (e.g. `priority=100` vs `priority=10`) wins.
3.  **Recency Tiebreak**: If multiple rules have the exact same action and priority, the conflict resolver falls back to the creation timestamp (`created_at`). The most recently created rule wins.

### Q4: What happens when a tool needs human approval but the approver is offline?
We handle approval lifecycle using a strict time-to-live (TTL) boundary:
1.  **State Machine Polling**: When a tool requires approval, the agent enters `AWAITING_APPROVAL` state and polls Redis for an decision.
2.  **Expiration Boundary**: The approval request is initialized with a TTL (default: 60 seconds).
3.  **Automatic Rejection (Fail-Secure)**: If the TTL expires and no human response is registered in Redis, the waiter function times out. The approval request status transitions to `EXPIRED` (decided by `SYSTEM_TIMEOUT`). The decision is recorded as `approved=False`. The tool call fails-secure, returning "Reviewer rejected or timed out" to the agent.

---

## Cryptographic Guarantees & Chain of Custody

### Chained Audit Logging
To guarantee the audit log is an immutable source of truth, we enforce a hash-chain (similar to a block chain) in `AuditRepository`:
$$\text{Hash}_n = \text{SHA256}(\text{Hash}_{n-1} + \text{DecisionJSON}_n)$$
Every database transaction selects the latest entry's hash using `with_for_update()`. This locks the row, ensuring that concurrent requests serialize and cannot produce split-brain logs with the same parent hash.
If any historical decision is altered, or a row is deleted, the chain integrity validator `verify_chain_integrity()` will fail because the subsequent hashes will no longer match the recalculated results.

### Signed Policy Decisions
Every decision returned by the `PolicyEngine` is signed:
$$\text{Signature} = \text{HMAC-SHA256}(\text{SecretKey}, \text{DecisionPayload})$$
This prevents actors from intercepting decisions in-flight and swapping a `BLOCK` decision for an `ALLOW` decision. The `AgentLoop` verifies the signature of the decision before initiating tool execution.
