export interface PolicyRule {
  id: string;
  name: string;
  description: string;
  rule_type: "BLOCK_TOOL" | "REQUIRE_APPROVAL" | "VALIDATE_INPUT" | "TOKEN_BUDGET" | "INTENT_BLOCK";
  target_tool: string | null;
  conditions: any;
  priority: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface PolicyDecision {
  decision: "ALLOW" | "BLOCK" | "REQUIRE_APPROVAL";
  tool_name: string;
  tool_args: any;
  conversation_id: string;
  applied_rules: string[];
  block_reason: string | null;
  requires_approval_id: string | null;
  token_count: number;
  timestamp: string;
  signature: string;
  rules_hash: string;
}

export interface AuditEntry {
  id: string;
  decision: PolicyDecision;
  previous_hash: string;
  entry_hash: string;
  created_at: string;
}

export interface ApprovalRequest {
  id: string;
  conversation_id: string;
  tool_name: string;
  tool_args: any;
  created_at: string;
  expires_at: string;
  status: "pending" | "approved" | "denied" | "expired";
}

export interface MCPServer {
  name: string;
  transport: "stdio" | "sse";
  url?: string;
  command?: string[];
  health: "HEALTHY" | "DEGRADED" | "DOWN";
}

export interface MCPTool {
  name: string;
  description: string;
  inputSchema: any;
}
