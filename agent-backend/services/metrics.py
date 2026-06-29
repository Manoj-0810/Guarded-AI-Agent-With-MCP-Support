from prometheus_client import Counter, Gauge, Histogram

# policy_decisions_total - counter labelled by decision, tool_name, agent_id
POLICY_DECISIONS_TOTAL = Counter(
    "policy_decisions_total",
    "Total number of policy decisions",
    ["decision", "tool_name", "agent_id"]
)

# injection_detections_total - counter for prompt injection blocks
INJECTION_DETECTIONS_TOTAL = Counter(
    "injection_detections_total",
    "Total number of prompt injection detections",
    ["tool_name", "agent_id"]
)

# mcp_server_health - gauge labelled by server_name with value 0/1
MCP_SERVER_HEALTH = Gauge(
    "mcp_server_health",
    "Health status of MCP servers (1 for healthy/connected, 0 for disconnected)",
    ["server_name"]
)

# agent_loop_duration_seconds - histogram for full agent loop execution time
AGENT_LOOP_DURATION_SECONDS = Histogram(
    "agent_loop_duration_seconds",
    "Duration of the agent loop execution in seconds",
    buckets=(1.0, 2.5, 5.0, 10.0, 30.0, 60.0, float("inf"))
)
