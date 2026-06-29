"use client";

import React from "react";
import ChatInterface from "../components/ChatInterface";
import AuditLog from "../components/AuditLog";
import MCPServerStatus from "../components/MCPServerStatus";
import TokenBudgetMeter from "../components/TokenBudgetMeter";
import { StateMachineVisualizer } from "../components/StateMachineVisualizer";
import { useAgent } from "../context/AgentContext";

export default function WarRoomPage() {
  const {
    conversationId,
    messages,
    agentState,
    activeTool,
    activeBlockReason,
    servers,
    auditLogs,
    tokensUsed,
    input,
    setInput,
    sendMessage,
    handleNewSession,
  } = useAgent();

  return (
    <div className="flex-1 grid grid-cols-1 lg:grid-cols-3 gap-6 h-[calc(100vh-100px)] overflow-hidden">
      {/* Left side panel: Chat Room & Status (65%) */}
      <div className="lg:col-span-2 flex flex-col gap-4 h-full overflow-hidden">
        {/* Token and Server Status Widgets */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 flex-shrink-0">
          <TokenBudgetMeter tokensUsed={tokensUsed} maxTokens={15000} />
          <MCPServerStatus servers={servers} />
        </div>

        {/* State Machine visualizer */}
        <div className="flex-shrink-0">
          <StateMachineVisualizer currentState={agentState} />
        </div>

        {/* Chat Bubbles */}
        <div className="flex-1 min-h-0">
          <ChatInterface
            conversationId={conversationId}
            agentState={agentState}
            activeTool={activeTool}
            activeBlockReason={activeBlockReason}
            onSendMessage={sendMessage}
            messages={messages}
            onNewSession={handleNewSession}
            input={input}
            onInputChange={setInput}
          />
        </div>
      </div>

      {/* Right side panel: Audit Decision Trails (35%) */}
      <div className="lg:col-span-1 h-full overflow-hidden">
        <AuditLog entries={auditLogs} />
      </div>
    </div>
  );
}
