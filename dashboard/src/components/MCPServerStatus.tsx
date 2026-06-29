import React, { useEffect, useState } from "react";
import { Server, Activity, AlertTriangle, ShieldCheck } from "lucide-react";
import { MCPServer } from "../lib/types";
import api from "../lib/api";

interface MCPServerStatusProps {
  servers: MCPServer[];
}

export const MCPServerStatus: React.FC<MCPServerStatusProps> = ({ servers }) => {
  const getHealthColor = (health: MCPServer["health"]) => {
    switch (health) {
      case "HEALTHY":
        return "bg-decision-allow shadow-[0_0_8px_#22C55E]";
      case "DEGRADED":
        return "bg-decision-pending shadow-[0_0_8px_#F59E0B]";
      default:
        return "bg-decision-block shadow-[0_0_8px_#EF4444]";
    }
  };

  return (
    <div className="bg-bg-surface border border-bg-border rounded-lg p-4">
      <div className="flex items-center gap-2 mb-3">
        <Server className="w-4 h-4 text-accent-blue" />
        <h3 className="text-sm font-semibold uppercase tracking-wider text-text-primary">MCP Servers Status</h3>
      </div>
      
      {servers.length === 0 ? (
        <div className="text-xs text-text-muted">No servers configured.</div>
      ) : (
        <div className="space-y-3">
          {servers.map((srv) => (
            <div key={srv.name} className="flex items-center justify-between border-b border-bg-border/50 pb-2 last:border-0 last:pb-0">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-mono font-medium text-text-primary">{srv.name}</span>
                  <span className="text-[10px] uppercase font-mono tracking-wider px-1 bg-bg-elevated text-text-secondary border border-bg-border rounded">
                    {srv.transport}
                  </span>
                </div>
                <div className="text-[11px] text-text-secondary font-mono mt-0.5 truncate max-w-[200px]" title={srv.url || srv.command?.join(" ")}>
                  {srv.transport === "sse" ? srv.url : srv.command?.join(" ")}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-mono font-medium uppercase text-text-secondary">{srv.health}</span>
                <span className={`w-2.5 h-2.5 rounded-full ${getHealthColor(srv.health)}`} />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
export default MCPServerStatus;
