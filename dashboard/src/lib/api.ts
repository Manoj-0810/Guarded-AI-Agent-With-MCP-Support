import { PolicyRule, ApprovalRequest, AuditEntry, MCPServer, MCPTool } from "./types";

export const getApiUrl = () => {
  if (typeof window !== "undefined") {
    // Check if env variable is set or default to host
    const envUrl = process.env.NEXT_PUBLIC_API_URL;
    if (envUrl) return envUrl;
    return `http://${window.location.hostname}:8000`;
  }
  return "http://localhost:8000";
};

export const getWsUrl = () => {
  if (typeof window !== "undefined") {
    const envUrl = process.env.NEXT_PUBLIC_WS_URL;
    if (envUrl) return envUrl;
    return `ws://${window.location.hostname}:8000`;
  }
  return "ws://localhost:8000";
};

const request = async (path: string, options: RequestInit = {}) => {
  const url = `${getApiUrl()}${path}`;
  const apiKey = process.env.NEXT_PUBLIC_ADMIN_API_KEY || "admin_secret_key_change_me";
  const headers = {
    "Content-Type": "application/json",
    "X-API-Key": apiKey,
    ...(options.headers || {}),
  };
  const res = await fetch(url, { ...options, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "API Request Failed");
  }
  return res.json();
};

export const api = {
  // Chat
  create_chat_message: (conversationId: string | null, message: string): Promise<{ conversation_id: string; message_id: string }> =>
    request("/api/chat", {
      method: "POST",
      body: JSON.stringify({ conversation_id: conversationId, message }),
    }),

  getConversationMessages: (conversationId: string): Promise<any[]> =>
    request(`/api/chat/${conversationId}/messages`),


  // Policy CRUD
  listPolicies: (): Promise<PolicyRule[]> => request("/api/policy/rules"),
  createPolicy: (rule: Omit<PolicyRule, "id" | "created_at" | "updated_at">): Promise<{ success: boolean; rule_id: string }> =>
    request("/api/policy/rules", { method: "POST", body: JSON.stringify(rule) }),
  simulatePolicy: (payload: { tool_name: string; tool_args: any; token_count?: number; message_history?: any[] }): Promise<any> =>
    request("/api/policy/simulate", { method: "POST", body: JSON.stringify(payload) }),
  updatePolicy: (id: string, updates: Partial<PolicyRule>): Promise<{ success: boolean }> =>
    request(`/api/policy/rules/${id}`, { method: "PUT", body: JSON.stringify(updates) }),
  deletePolicy: (id: string): Promise<{ success: boolean }> =>
    request(`/api/policy/rules/${id}`, { method: "DELETE" }),
  togglePolicy: (id: string): Promise<{ success: boolean; is_active: boolean }> =>
    request(`/api/policy/rules/${id}/toggle`, { method: "PATCH" }),
  reorderPolicies: (idList: string[]): Promise<{ success: boolean }> =>
    request("/api/policy/rules/reorder", { method: "PUT", body: JSON.stringify({ id_list: idList }) }),
  getPolicyHash: (): Promise<{ hash: string }> => request("/api/policy/hash"),
  listSnapshots: (): Promise<any[]> => request("/api/policy/snapshots"),
  restoreSnapshot: (id: string): Promise<{ success: boolean }> =>
    request(`/api/policy/snapshots/${id}/restore`, { method: "POST" }),

  // Approvals
  listPendingApprovals: (): Promise<ApprovalRequest[]> => request("/api/approvals/pending"),
  decideApproval: (id: string, approved: boolean, decidedBy: string = "human"): Promise<{ success: boolean; status: string }> =>
    request(`/api/approvals/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({ approved, decided_by: decidedBy }),
    }),

  // Audit Logs
  listAuditLogs: (limit: number = 50, offset: number = 0): Promise<{ total: number; limit: number; offset: number; entries: AuditEntry[] }> =>
    request(`/api/audit/entries?limit=${limit}&offset=${offset}`),
  getAuditLog: (id: string): Promise<AuditEntry> => request(`/api/audit/entries/${id}`),
  verifyAuditLog: (id: string): Promise<{ id: string; verified: boolean; reason: string }> =>
    request(`/api/audit/verify/${id}`),

  // MCP monitoring
  listMCPServers: (): Promise<MCPServer[]> => request("/api/mcp/servers"),
  listMCPTools: (): Promise<MCPTool[]> => request("/api/mcp/tools"),
};
export default api;
