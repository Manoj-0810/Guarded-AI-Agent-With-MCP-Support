import React, { useEffect, useState } from "react";
import { Clock, ShieldAlert, Check, X } from "lucide-react";
import { ApprovalRequest } from "../lib/types";
import api from "../lib/api";

interface ApprovalQueueProps {
  approvals: ApprovalRequest[];
  onDecision: () => void;
}

export const ApprovalQueue: React.FC<ApprovalQueueProps> = ({ approvals, onDecision }) => {
  const [timers, setTimers] = useState<Record<string, number>>({});

  useEffect(() => {
    const updateTimers = () => {
      const newTimers: Record<string, number> = {};
      const now = new Date().getTime();
      
      approvals.forEach((req) => {
        const expiry = new Date(req.expires_at).getTime();
        const diff = Math.max(0, Math.floor((expiry - now) / 1000));
        newTimers[req.id] = diff;
      });
      
      setTimers(newTimers);
    };

    updateTimers();
    const interval = setInterval(updateTimers, 1000);
    return () => clearInterval(interval);
  }, [approvals]);

  const handleDecision = async (id: string, approved: boolean) => {
    try {
      await api.decideApproval(id, approved);
      onDecision();
    } catch (err) {
      console.error("Failed to make approval decision:", err);
    }
  };

  if (approvals.length === 0) {
    return (
      <div className="bg-bg-surface border border-bg-border rounded-lg p-6 text-center">
        <ShieldAlert className="w-8 h-8 text-text-muted mx-auto mb-2" />
        <h4 className="text-sm font-semibold text-text-primary">Approval Queue Clear</h4>
        <p className="text-xs text-text-secondary mt-1">No execution requests are currently awaiting human approval.</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {approvals.map((req) => {
        const timeLeft = timers[req.id] ?? 60;
        const isExpired = timeLeft <= 0;

        return (
          <div
            key={req.id}
            className={`bg-bg-surface border rounded-lg p-4 relative overflow-hidden transition-all duration-300 ${
              isExpired ? "border-decision-block/30 opacity-70" : "border-bg-border"
            }`}
          >
            {/* Header */}
            <div className="flex justify-between items-start mb-3">
              <div>
                {isExpired ? (
                  <span className="text-[10px] tracking-wider font-mono uppercase bg-bg-elevated px-1.5 py-0.5 border border-decision-block/30 rounded text-decision-block font-semibold">
                    Request Expired
                  </span>
                ) : (
                  <span className="text-[10px] tracking-wider font-mono uppercase bg-bg-elevated px-1.5 py-0.5 border border-bg-border rounded text-accent-blue font-semibold animate-pulse">
                    Awaiting Authorization
                  </span>
                )}
                <h4 className="text-sm font-semibold text-text-primary mt-1 font-mono">{req.tool_name}</h4>
              </div>
              
              <div
                className={`flex items-center gap-1 text-xs font-mono font-semibold ${
                  isExpired ? "text-decision-block" : "text-decision-pending"
                }`}
              >
                <Clock className="w-3.5 h-3.5" />
                <span>{isExpired ? "EXPIRED" : `${timeLeft}s`}</span>
              </div>
            </div>

            {/* Code Arguments */}
            <div className="bg-bg-primary border border-bg-border rounded p-2 mb-4 max-h-36 overflow-y-auto">
              <pre className="text-[11px] font-mono text-text-code whitespace-pre-wrap leading-tight">
                {JSON.stringify(req.tool_args, null, 2)}
              </pre>
            </div>

            {/* Actions */}
            {isExpired ? (
              <button
                onClick={onDecision}
                className="w-full py-1.5 bg-bg-elevated border border-bg-border text-text-secondary hover:text-text-primary hover:bg-bg-primary text-xs font-bold rounded transition"
              >
                Dismiss Expired Request
              </button>
            ) : (
              <div className="flex gap-2">
                <button
                  onClick={() => handleDecision(req.id, true)}
                  className="flex-1 flex items-center justify-center gap-1.5 py-1.5 bg-decision-allowBg border border-decision-allow text-decision-allow hover:bg-decision-allow hover:text-bg-primary text-xs font-bold rounded transition"
                >
                  <Check className="w-4 h-4" />
                  Approve
                </button>
                <button
                  onClick={() => handleDecision(req.id, false)}
                  className="flex-1 flex items-center justify-center gap-1.5 py-1.5 bg-decision-blockBg border border-decision-block text-decision-block hover:bg-decision-block hover:text-bg-primary text-xs font-bold rounded transition"
                >
                  <X className="w-4 h-4" />
                  Deny
                </button>
              </div>
            )}

            {/* Time progress bar */}
            {!isExpired && (
              <div
                className="absolute bottom-0 left-0 h-0.5 bg-decision-pending transition-all duration-1000 ease-linear"
                style={{ width: `${(timeLeft / 60) * 100}%` }}
              />
            )}
          </div>
        );
      })}
    </div>
  );
};
export default ApprovalQueue;
