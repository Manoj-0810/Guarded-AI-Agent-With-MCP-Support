"use client";

import React, { useState, useEffect } from "react";
import { KeyRound, ShieldAlert, ShieldCheck, RefreshCw, CheckCircle2, XCircle } from "lucide-react";
import api from "../../lib/api";
import { AuditEntry } from "../../lib/types";
import DecisionBadge from "../../components/DecisionBadge";

export default function AuditLogsPage() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState<Record<string, boolean>>({});
  const [results, setResults] = useState<Record<string, { ok: boolean; msg: string }>>({});

  const fetchLogs = async () => {
    try {
      setLoading(true);
      const res = await api.listAuditLogs(100, 0);
      setEntries(res.entries);
      setTotal(res.total);
    } catch (err) {
      console.error("Failed to load audit logs:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
  }, []);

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
    <div className="flex-1 flex flex-col gap-6 max-w-6xl mx-auto w-full h-[calc(100vh-100px)] overflow-hidden">
      {/* Title */}
      <div className="flex justify-between items-center flex-shrink-0">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-text-primary">Tamper-Evident Audit Ledger</h2>
          <p className="text-xs text-text-secondary mt-1">
            Chained cryptographic log records verifying agent actions and policy decisions. Total records: {total}
          </p>
        </div>
        
        <button
          onClick={fetchLogs}
          className="p-2 border border-bg-border hover:bg-bg-elevated rounded-lg transition text-text-secondary hover:text-text-primary"
          title="Refresh Audit Logs"
        >
          <RefreshCw className="w-4 h-4" />
        </button>
      </div>

      {/* Table */}
      <div className="flex-1 border border-bg-border bg-bg-surface rounded-lg overflow-hidden flex flex-col">
        {loading ? (
          <div className="text-center py-20 text-xs font-mono text-text-secondary">Loading ledger entries...</div>
        ) : entries.length === 0 ? (
          <div className="text-center py-20 text-xs font-mono text-text-muted">No entries found.</div>
        ) : (
          <div className="overflow-y-auto flex-1">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-bg-elevated border-b border-bg-border text-[10px] font-mono font-semibold uppercase tracking-wider text-text-secondary">
                  <th className="px-4 py-2.5">Timestamp</th>
                  <th className="px-4 py-2.5">Decision</th>
                  <th className="px-4 py-2.5">Tool Name</th>
                  <th className="px-4 py-2.5">Tool Arguments</th>
                  <th className="px-4 py-2.5">Node Hash</th>
                  <th className="px-4 py-2.5 text-right">Integrity check</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-bg-border/40 font-mono text-xs">
                {entries.map((entry) => {
                  const dec = entry.decision;
                  const res = results[entry.id];
                  const isVerifying = verifying[entry.id];

                  return (
                    <tr key={entry.id} className="hover:bg-bg-elevated/40 transition">
                      <td className="px-4 py-3 text-text-secondary whitespace-nowrap">
                        {new Date(entry.created_at).toLocaleString()}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        <DecisionBadge decision={dec.decision} />
                      </td>
                      <td className="px-4 py-3 text-text-primary font-bold">{dec.tool_name}</td>
                      <td className="px-4 py-3 text-text-secondary max-w-[200px] truncate" title={JSON.stringify(dec.tool_args)}>
                        {JSON.stringify(dec.tool_args)}
                      </td>
                      <td className="px-4 py-3 text-text-muted" title={`Previous: ${entry.previous_hash}\nCurrent: ${entry.entry_hash}`}>
                        {entry.entry_hash.substring(0, 12)}...
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap">
                        {res ? (
                          <div className={`inline-flex items-center gap-1 font-bold ${res.ok ? "text-decision-allow" : "text-decision-block"}`}>
                            {res.ok ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
                            <span className="text-[10px] font-sans" title={res.msg}>{res.ok ? "VERIFIED" : "COMPROMISED"}</span>
                          </div>
                        ) : (
                          <button
                            onClick={() => handleVerify(entry.id)}
                            disabled={isVerifying}
                            className="bg-bg-elevated hover:bg-bg-border border border-bg-border text-text-primary px-2.5 py-1 rounded font-bold text-[10px] hover:text-accent-blue transition disabled:opacity-50"
                          >
                            {isVerifying ? "Verifying..." : "Verify"}
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
