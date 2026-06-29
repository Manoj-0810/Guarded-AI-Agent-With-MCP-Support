"use client";

import React, { useState, useEffect } from "react";
import { Plus, ShieldAlert, ArrowUp, ArrowDown, Play, RotateCcw, ShieldCheck, History } from "lucide-react";
import api from "../../lib/api";
import { PolicyRule, MCPTool } from "../../lib/types";
import PolicyRuleCard from "../../components/PolicyRuleCard";
import PolicyEditor from "../../components/PolicyEditor";

export default function PolicyRulesPage() {
  const [rules, setRules] = useState<PolicyRule[]>([]);
  const [tools, setTools] = useState<MCPTool[]>([]);
  const [snapshots, setSnapshots] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  
  // Modals / Editor
  const [isEditorOpen, setIsEditorOpen] = useState(false);
  const [editingRule, setEditingRule] = useState<PolicyRule | null>(null);

  // Simulation Form State
  const [simToolName, setSimToolName] = useState("");
  const [simToolArgs, setSimToolArgs] = useState("{}");
  const [simResult, setSimResult] = useState<any>(null);
  const [simLoading, setSimLoading] = useState(false);
  const [simError, setSimError] = useState<string | null>(null);

  const fetchRulesAndTools = async () => {
    try {
      setLoading(true);
      const [rulesList, toolsList, snapshotsList] = await Promise.all([
        api.listPolicies(),
        api.listMCPTools(),
        api.listSnapshots()
      ]);
      setRules(rulesList);
      setTools(toolsList);
      setSnapshots(snapshotsList);
      
      // Default simulation tool name to first tool if available
      if (toolsList.length > 0 && !simToolName) {
        setSimToolName(toolsList[0].name);
      }
    } catch (err) {
      console.error("Failed to load policies data:", err);
    } finally {
      setLoading(false);
    }
  };

  const refreshSnapshots = async () => {
    try {
      const list = await api.listSnapshots();
      setSnapshots(list);
    } catch (err) {
      console.error("Failed to refresh snapshots:", err);
    }
  };

  useEffect(() => {
    fetchRulesAndTools();
  }, []);

  const handleToggle = async (id: string) => {
    try {
      const res = await api.togglePolicy(id);
      setRules((prev) =>
        prev.map((r) => (r.id === id ? { ...r, is_active: res.is_active } : r))
      );
      await refreshSnapshots();
    } catch (err) {
      console.error("Failed to toggle policy:", err);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Are you sure you want to delete this rule?")) return;
    try {
      await api.deletePolicy(id);
      setRules((prev) => prev.filter((r) => r.id !== id));
      await refreshSnapshots();
    } catch (err) {
      console.error("Failed to delete rule:", err);
    }
  };

  const handleEdit = (rule: PolicyRule) => {
    setEditingRule(rule);
    setIsEditorOpen(true);
  };

  const handleAdd = () => {
    setEditingRule(null);
    setIsEditorOpen(true);
  };

  const handleSave = async (ruleData: any) => {
    try {
      if (editingRule) {
        await api.updatePolicy(editingRule.id, ruleData);
      } else {
        await api.createPolicy(ruleData);
      }
      setIsEditorOpen(false);
      setEditingRule(null);
      await fetchRulesAndTools(); // Refresh
    } catch (err) {
      console.error("Failed to save rule:", err);
    }
  };

  // Safe up/down priority sorting
  const moveRule = async (index: number, direction: "up" | "down") => {
    const nextIndex = direction === "up" ? index - 1 : index + 1;
    if (nextIndex < 0 || nextIndex >= rules.length) return;

    const newRules = [...rules];
    // Swap elements
    const temp = newRules[index];
    newRules[index] = newRules[nextIndex];
    newRules[nextIndex] = temp;

    // Instantly update UI
    setRules(newRules);

    // Call reorder API using the new ID list ordered by priority
    try {
      const ids = newRules.map((r) => r.id);
      await api.reorderPolicies(ids);
      // Re-fetch to synchronize priorities
      const rulesList = await api.listPolicies();
      setRules(rulesList);
      await refreshSnapshots();
    } catch (err) {
      console.error("Failed to reorder policies in DB:", err);
      await fetchRulesAndTools(); // Rollback
    }
  };

  // Run Dry-run Policy Simulation
  const handleSimulate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSimLoading(true);
    setSimResult(null);
    setSimError(null);

    try {
      let parsedArgs = {};
      try {
        parsedArgs = JSON.parse(simToolArgs);
      } catch (err) {
        throw new Error("Invalid tool arguments JSON. Make sure it is valid JSON.");
      }

      const res = await api.simulatePolicy({
        tool_name: simToolName,
        tool_args: parsedArgs,
        token_count: 100,
        message_history: []
      });

      setSimResult(res);
    } catch (err: any) {
      setSimError(err.message || "Failed to simulate policy check.");
    } finally {
      setSimLoading(false);
    }
  };

  // Restore snapshot rollback
  const handleRestoreSnapshot = async (snapshotId: string, desc: string) => {
    if (!confirm(`Are you sure you want to rollback to the snapshot: "${desc}"?`)) return;
    try {
      setLoading(true);
      await api.restoreSnapshot(snapshotId);
      alert("Policy rules successfully rolled back!");
      await fetchRulesAndTools();
    } catch (err: any) {
      alert(`Rollback failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 grid grid-cols-1 lg:grid-cols-3 gap-6 h-[calc(100vh-100px)] overflow-hidden">
      {/* Left Column (Main rules configuration) (60%) */}
      <div className="lg:col-span-2 flex flex-col gap-4 h-full overflow-hidden">
        {/* Page Title & Button */}
        <div className="flex justify-between items-center flex-shrink-0">
          <div>
            <h2 className="text-lg font-bold tracking-tight text-text-primary">Policy Guardrails Configuration</h2>
            <p className="text-[11px] text-text-secondary mt-0.5">
              Configure org-level policies checked at agent runtime before any tool calls execute.
            </p>
          </div>
          
          <button
            onClick={handleAdd}
            className="bg-accent-blue hover:bg-accent-blue/90 border border-accent-blue text-text-primary px-3 py-1.5 rounded text-xs font-bold flex items-center gap-1.5 transition"
          >
            <Plus className="w-3.5 h-3.5" />
            Add Guardrail
          </button>
        </div>

        {/* Rules list */}
        <div className="flex-1 overflow-y-auto pr-1">
          {loading ? (
            <div className="text-center py-10 text-xs font-mono text-text-secondary animate-pulse">Loading guardrails list...</div>
          ) : rules.length === 0 ? (
            <div className="bg-bg-surface border border-bg-border rounded-lg p-10 text-center">
              <ShieldAlert className="w-10 h-10 text-text-muted mx-auto mb-3" />
              <h4 className="text-sm font-semibold text-text-primary">No Rules Configured</h4>
              <p className="text-xs text-text-secondary mt-1 max-w-sm mx-auto">
                Any tool execution request will default to ALLOW. Create rules to restrict code execution, require approvals, or audit inputs.
              </p>
            </div>
          ) : (
            <div className="space-y-3 pb-6">
              {rules.map((rule, idx) => (
                <PolicyRuleCard
                  key={rule.id}
                  rule={rule}
                  onToggle={handleToggle}
                  onEdit={handleEdit}
                  onDelete={handleDelete}
                  dragHandleProps={{
                    children: (
                      <div className="flex flex-col gap-1 mt-0.5">
                        <button
                          onClick={() => moveRule(idx, "up")}
                          disabled={idx === 0}
                          className="p-0.5 hover:bg-bg-elevated text-text-muted hover:text-text-primary rounded disabled:opacity-30"
                          title="Move Up (Increase Priority)"
                        >
                          <ArrowUp className="w-3 h-3" />
                        </button>
                        <button
                          onClick={() => moveRule(idx, "down")}
                          disabled={idx === rules.length - 1}
                          className="p-0.5 hover:bg-bg-elevated text-text-muted hover:text-text-primary rounded disabled:opacity-30"
                          title="Move Down (Decrease Priority)"
                        >
                          <ArrowDown className="w-3 h-3" />
                        </button>
                      </div>
                    ),
                  }}
                />
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Right Column (Simulation & Snapshot Rollbacks) (40%) */}
      <div className="lg:col-span-1 flex flex-col gap-4 h-full overflow-hidden">
        {/* Policy Simulator Form */}
        <div className="bg-slate-950 border border-slate-800/80 rounded-xl p-4 flex flex-col flex-shrink-0">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2.5 flex items-center gap-1.5">
            <Play className="w-3.5 h-3.5 text-indigo-400" />
            Dry-Run Policy Simulator
          </h3>
          <form onSubmit={handleSimulate} className="space-y-3">
            <div>
              <label className="block text-[10px] text-slate-500 font-semibold mb-1 uppercase">Target Tool</label>
              {tools.length === 0 ? (
                <input
                  type="text"
                  value={simToolName}
                  onChange={(e) => setSimToolName(e.target.value)}
                  placeholder="vault__vault_read_file"
                  className="w-full text-xs bg-slate-900 border border-slate-800 rounded p-1.5 text-slate-300 font-mono"
                  required
                />
              ) : (
                <select
                  value={simToolName}
                  onChange={(e) => setSimToolName(e.target.value)}
                  className="w-full text-xs bg-slate-900 border border-slate-800 rounded p-1.5 text-slate-300 font-mono"
                >
                  {tools.map((t) => (
                    <option key={t.name} value={t.name}>
                      {t.name}
                    </option>
                  ))}
                </select>
              )}
            </div>
            <div>
              <label className="block text-[10px] text-slate-500 font-semibold mb-1 uppercase">Tool Arguments (JSON)</label>
              <textarea
                value={simToolArgs}
                onChange={(e) => setSimToolArgs(e.target.value)}
                rows={2}
                className="w-full text-xs bg-slate-900 border border-slate-800 rounded p-1.5 text-slate-300 font-mono"
                required
              />
            </div>
            <button
              type="submit"
              disabled={simLoading}
              className="w-full bg-indigo-600 hover:bg-indigo-500 text-white font-bold py-1.5 rounded text-xs transition flex items-center justify-center gap-1.5"
            >
              {simLoading ? "Simulating..." : "Evaluate Decision"}
            </button>
          </form>

          {/* Simulation Output */}
          {simError && (
            <div className="mt-3 text-rose-400 text-[11px] bg-rose-950/20 border border-rose-900/30 p-2 rounded">
              {simError}
            </div>
          )}
          {simResult && (
            <div className="mt-3 bg-slate-900/80 border border-slate-800 rounded p-2.5">
              <div className="flex justify-between items-center mb-1.5">
                <span className="text-[10px] text-slate-400 uppercase font-semibold">Simulated Decision</span>
                <span
                  className={`text-[10px] font-bold px-1.5 py-0.5 rounded uppercase font-mono ${
                    simResult.decision === "ALLOW"
                      ? "bg-emerald-950/50 border border-emerald-900/40 text-emerald-400"
                      : simResult.decision === "BLOCK"
                      ? "bg-rose-950/50 border border-rose-900/40 text-rose-400"
                      : "bg-amber-950/50 border border-amber-900/40 text-amber-400"
                  }`}
                >
                  {simResult.decision}
                </span>
              </div>
              {simResult.block_reason && (
                <div className="text-[11px] text-rose-400 mb-1">
                  Reason: <span className="font-mono">{simResult.block_reason}</span>
                </div>
              )}
              <div className="text-[10px] text-slate-500">
                Matched rules:{" "}
                <span className="font-mono text-slate-300">
                  {simResult.applied_rule_ids && simResult.applied_rule_ids.length > 0
                    ? simResult.applied_rule_ids.join(", ")
                    : "none"}
                </span>
              </div>
            </div>
          )}
        </div>

        {/* Snapshot History list */}
        <div className="bg-slate-950 border border-slate-800/80 rounded-xl p-4 flex flex-col flex-1 min-h-0">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2 flex items-center gap-1.5 flex-shrink-0">
            <History className="w-3.5 h-3.5 text-indigo-400" />
            Policy Rollback Snapshots
          </h3>
          <div className="flex-1 overflow-y-auto space-y-2 pr-1 min-h-0">
            {snapshots.length === 0 ? (
              <div className="text-center py-8 text-[11px] text-slate-600 font-mono">No snapshot history found.</div>
            ) : (
              snapshots.map((s) => (
                <div
                  key={s.id}
                  className="bg-slate-900/50 border border-slate-900 rounded p-2 flex justify-between items-center gap-3 transition hover:border-slate-800"
                >
                  <div className="min-w-0">
                    <p className="text-[11px] font-bold text-slate-300 truncate">{s.description || "Policy snap"}</p>
                    <p className="text-[9px] text-slate-500 mt-0.5 font-mono">
                      {new Date(s.timestamp).toLocaleString()} • {s.rules_count} rules
                    </p>
                  </div>
                  <button
                    onClick={() => handleRestoreSnapshot(s.id, s.description)}
                    className="flex-shrink-0 p-1 hover:bg-slate-800 text-slate-400 hover:text-white rounded border border-slate-850 hover:border-slate-700 transition"
                    title="Rollback (Restore Snapshot)"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
