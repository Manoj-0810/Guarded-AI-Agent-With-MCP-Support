import React, { useState } from "react";
import { ShieldCheck, ShieldAlert, KeyRound, ExternalLink, HelpCircle } from "lucide-react";
import { AuditEntry } from "../lib/types";
import DecisionBadge from "./DecisionBadge";
import api from "../lib/api";

interface AuditLogProps {
  entries: AuditEntry[];
}

export const AuditLog: React.FC<AuditLogProps> = ({ entries }) => {
  const [verifying, setVerifying] = useState<Record<string, boolean>>({});
  const [results, setResults] = useState<Record<string, { ok: boolean; msg: string }>>({});

  const handleVerify = async (id: string) => {
    setVerifying((prev) => ({ ...prev, [id]: true }));
    try {
      const res = await api.verifyAuditLog(id);
      setResults((prev) => ({ ...prev, [id]: { ok: res.verified, msg: res.reason } }));
    } catch (err: any) {
      setResults((prev) => ({ ...prev, [id]: { ok: false, msg: err.message || "Verification failed" } }));
    } finally {
      setVerifying((prev) => ({ ...prev, [id]: false }));
    }
  };

  return (
    <div className="bg-bg-surface border border-bg-border rounded-lg p-4 h-full flex flex-col">
      <div className="flex items-center gap-2 mb-3">
        <KeyRound className="w-4 h-4 text-decision-signed" />
        <h3 className="text-sm font-semibold uppercase tracking-wider text-text-primary">Real-Time Security Feed</h3>
      </div>

      {entries.length === 0 ? (
        <div className="text-xs text-text-muted flex-1 flex items-center justify-center border border-dashed border-bg-border rounded-lg p-4">
          No security decisions logged yet.
        </div>
      ) : (
        <div className="space-y-3 overflow-y-auto flex-1 pr-1">
          {entries.map((entry) => {
            const dec = entry.decision;
            const res = results[entry.id];
            const isVerifying = verifying[entry.id];

            return (
              <div
                key={entry.id}
                className="p-3 bg-bg-primary border border-bg-border rounded-lg transition-all hover:border-bg-border/80"
              >
                {/* Header */}
                <div className="flex items-start justify-between mb-1.5">
                  <div className="flex items-center gap-1.5">
                    <DecisionBadge decision={dec.decision} />
                    {dec.signature && (
                      <span
                        className="inline-flex items-center gap-0.5 text-[9px] uppercase font-mono px-1 border border-decision-signed/20 text-decision-signed bg-decision-signedBg rounded"
                        title="HMAC-SHA256 Integrity Signed"
                      >
                        <ShieldCheck className="w-2.5 h-2.5" />
                        Signed
                      </span>
                    )}
                  </div>
                  <span className="text-[10px] font-mono text-text-muted">
                    {new Date(entry.created_at).toLocaleTimeString()}
                  </span>
                </div>

                {/* Details */}
                <div className="text-xs font-mono font-semibold text-text-primary truncate">
                  {dec.tool_name}
                </div>
                {dec.block_reason && (
                  <div className="text-[11px] font-mono text-decision-block mt-1 font-medium bg-decision-blockBg px-2 py-0.5 rounded border border-decision-block/10">
                    {dec.block_reason}
                  </div>
                )}

                {/* Verification Action */}
                <div className="flex items-center justify-between mt-2 pt-2 border-t border-bg-border/30">
                  <span className="text-[9px] font-mono text-text-muted truncate max-w-[120px]" title={entry.entry_hash}>
                    Hash: {entry.entry_hash.substring(0, 8)}...
                  </span>
                  
                  <button
                    onClick={() => handleVerify(entry.id)}
                    disabled={isVerifying}
                    className="inline-flex items-center gap-1 text-[10px] text-accent-blue font-bold hover:underline disabled:opacity-50"
                  >
                    {isVerifying ? "Verifying..." : "Verify Log"}
                    <ExternalLink className="w-2.5 h-2.5" />
                  </button>
                </div>

                {/* Verification result output */}
                {res && (
                  <div
                    className={`text-[10px] font-mono p-1.5 mt-2 rounded border flex items-start gap-1 ${
                      res.ok
                        ? "bg-decision-allowBg text-decision-allow border-decision-allow/20"
                        : "bg-decision-blockBg text-decision-block border-decision-block/20"
                    }`}
                  >
                    {res.ok ? (
                      <ShieldCheck className="w-3.5 h-3.5 mt-0.5 flex-shrink-0" />
                    ) : (
                      <ShieldAlert className="w-3.5 h-3.5 mt-0.5 flex-shrink-0" />
                    )}
                    <span className="leading-tight">{res.msg}</span>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
export default AuditLog;
