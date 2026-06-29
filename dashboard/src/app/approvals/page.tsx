"use client";

import React, { useState, useEffect, useCallback } from "react";
import api from "../../lib/api";
import { ApprovalRequest } from "../../lib/types";
import ApprovalQueue from "../../components/ApprovalQueue";
import useAgentEvents from "../../hooks/useAgentEvents";

export default function ApprovalsPage() {
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchApprovals = async () => {
    try {
      setLoading(true);
      const list = await api.listPendingApprovals();
      setApprovals(list);
    } catch (err) {
      console.error("Failed to fetch pending approvals list:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchApprovals();
  }, []);

  // Listen to WebSocket events to update list dynamically in real-time
  const handleWsEvent = useCallback((event: any) => {
    if (event.event === "state_changed" && event.state === "awaiting_approval" && event.approval_request) {
      // Append approval request
      const req: ApprovalRequest = {
        id: event.approval_request.id,
        conversation_id: event.conversation_id,
        tool_name: event.approval_request.tool_name,
        tool_args: event.approval_request.tool_args,
        created_at: new Date().toISOString(),
        expires_at: event.approval_request.expires_at,
        status: "pending"
      };
      setApprovals((prev) => [...prev, req]);
    }
    
    if (event.event === "approval_decided" || (event.event === "state_changed" && event.state === "blocked")) {
      const rId = event.request_id || event.approval_request?.id;
      if (rId) {
        setApprovals((prev) => prev.filter((r) => r.id !== rId));
      }
    }
  }, []);

  useAgentEvents(handleWsEvent);

  return (
    <div className="flex-1 flex flex-col gap-6 max-w-2xl mx-auto w-full h-[calc(100vh-100px)] overflow-hidden">
      <div>
        <h2 className="text-xl font-bold tracking-tight text-text-primary">Human Approval Gate</h2>
        <p className="text-xs text-text-secondary mt-1">
          Approve or deny sensitive execution tasks requested by the AI agent in real-time. Unanswered requests deny automatically.
        </p>
      </div>

      <div className="flex-1 overflow-y-auto pr-1">
        {loading ? (
          <div className="text-center py-10 text-xs font-mono text-text-secondary">Loading pending queue...</div>
        ) : (
          <div className="pb-6">
            <ApprovalQueue approvals={approvals} onDecision={fetchApprovals} />
          </div>
        )}
      </div>
    </div>
  );
}
