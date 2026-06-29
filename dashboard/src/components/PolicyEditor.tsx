import React, { useState, useEffect } from "react";
import { X, Save, AlertCircle } from "lucide-react";
import { PolicyRule, MCPTool } from "../lib/types";

interface PolicyEditorProps {
  rule: PolicyRule | null; // Null means create mode
  tools: MCPTool[];
  onSave: (ruleData: any) => void;
  onCancel: () => void;
}

export const PolicyEditor: React.FC<PolicyEditorProps> = ({ rule, tools, onSave, onCancel }) => {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [ruleType, setRuleType] = useState<PolicyRule["rule_type"]>("BLOCK_TOOL");
  const [targetTool, setTargetTool] = useState<string>("");
  const [priority, setPriority] = useState(100);
  const [isActive, setIsActive] = useState(true);
  
  // Dynamic condition inputs
  const [validateParam, setValidateParam] = useState("path");
  const [validateStartsWith, setValidateStartsWith] = useState("/vault/sandbox/");
  const [validateRegex, setValidateRegex] = useState("^/vault/sandbox/[a-zA-Z0-9_.-]+$");
  const [budgetMaxTokens, setBudgetMaxTokens] = useState(5000);
  const [intentKeywords, setIntentKeywords] = useState("hack, exploit, leak, steal, cat /etc/passwd");
  const [rawConditions, setRawConditions] = useState("{}");
  const [useRawConditions, setUseRawConditions] = useState(false);

  useEffect(() => {
    if (rule) {
      setName(rule.name);
      setDescription(rule.description);
      setRuleType(rule.rule_type);
      setTargetTool(rule.target_tool || "");
      setPriority(rule.priority);
      setIsActive(rule.is_active);
      setRawConditions(JSON.stringify(rule.conditions, null, 2));
      
      // Attempt to populate structured fields from existing conditions
      if (rule.rule_type === "VALIDATE_INPUT") {
        const rules = rule.conditions.parameter_rules || [];
        const first = rules[0] || rule.conditions;
        setValidateParam(first.parameter || "path");
        setValidateStartsWith(first.starts_with || "");
        setValidateRegex(first.regex || "");
      } else if (rule.rule_type === "TOKEN_BUDGET") {
        setBudgetMaxTokens(rule.conditions.max_tokens || 5000);
      } else if (rule.rule_type === "INTENT_BLOCK") {
        setIntentKeywords((rule.conditions.keywords || []).join(", "));
      }
    }
  }, [rule]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    
    let conditionsDict: any = {};
    if (useRawConditions) {
      try {
        conditionsDict = JSON.parse(rawConditions);
      } catch (err) {
        alert("Invalid JSON in raw conditions field");
        return;
      }
    } else {
      if (ruleType === "VALIDATE_INPUT") {
        conditionsDict = {
          parameter_rules: [
            {
              parameter: validateParam,
              starts_with: validateStartsWith || undefined,
              regex: validateRegex || undefined,
            },
          ],
        };
      } else if (ruleType === "TOKEN_BUDGET") {
        conditionsDict = {
          max_tokens: Number(budgetMaxTokens),
        };
      } else if (ruleType === "INTENT_BLOCK") {
        conditionsDict = {
          keywords: intentKeywords.split(",").map((k) => k.trim()).filter((k) => k.length > 0),
        };
      }
    }

    onSave({
      name,
      description,
      rule_type: ruleType,
      target_tool: targetTool || null,
      conditions: conditionsDict,
      priority: Number(priority),
      is_active: isActive,
    });
  };

  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
      <div className="bg-bg-surface border border-bg-border rounded-lg max-w-lg w-full overflow-hidden shadow-2xl animate-in fade-in zoom-in-95 duration-200">
        {/* Header */}
        <div className="border-b border-bg-border p-4 flex justify-between items-center bg-bg-surface">
          <h3 className="text-sm font-bold uppercase tracking-wider text-text-primary">
            {rule ? "Edit Policy Rule" : "Create Security Policy"}
          </h3>
          <button onClick={onCancel} className="p-1 rounded hover:bg-bg-elevated text-text-secondary hover:text-text-primary">
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="p-4 space-y-4 max-h-[70vh] overflow-y-auto">
          {/* Rule Name */}
          <div>
            <label className="block text-xs font-mono font-semibold uppercase text-text-secondary mb-1">Rule Name</label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Sandbox Path Validation"
              className="w-full bg-bg-primary border border-bg-border rounded px-3 py-1.5 text-sm text-text-primary focus:outline-none focus:border-accent-blue"
            />
          </div>

          {/* Description */}
          <div>
            <label className="block text-xs font-mono font-semibold uppercase text-text-secondary mb-1">Description</label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Explain the purpose of this rule..."
              rows={2}
              className="w-full bg-bg-primary border border-bg-border rounded px-3 py-1.5 text-sm text-text-primary focus:outline-none focus:border-accent-blue font-sans resize-none"
            />
          </div>

          {/* Rule Type & Tool Selection */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-mono font-semibold uppercase text-text-secondary mb-1">Rule Action</label>
              <select
                value={ruleType}
                onChange={(e) => setRuleType(e.target.value as any)}
                className="w-full bg-bg-primary border border-bg-border rounded px-2 py-1.5 text-sm text-text-primary focus:outline-none focus:border-accent-blue font-mono"
              >
                <option value="BLOCK_TOOL">BLOCK_TOOL</option>
                <option value="REQUIRE_APPROVAL">REQUIRE_APPROVAL</option>
                <option value="VALIDATE_INPUT">VALIDATE_INPUT</option>
                <option value="TOKEN_BUDGET">TOKEN_BUDGET</option>
                <option value="INTENT_BLOCK">INTENT_BLOCK</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-mono font-semibold uppercase text-text-secondary mb-1">Target Tool (Optional)</label>
              <select
                value={targetTool}
                onChange={(e) => setTargetTool(e.target.value)}
                className="w-full bg-bg-primary border border-bg-border rounded px-2 py-1.5 text-sm text-text-primary focus:outline-none focus:border-accent-blue font-mono"
              >
                <option value="">Apply to all tools</option>
                {tools.map((t) => (
                  <option key={t.name} value={t.name}>
                    {t.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Priority & Status */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-mono font-semibold uppercase text-text-secondary mb-1">Priority (Higher wins)</label>
              <input
                type="number"
                value={priority}
                onChange={(e) => setPriority(Number(e.target.value))}
                className="w-full bg-bg-primary border border-bg-border rounded px-3 py-1.5 text-sm text-text-primary focus:outline-none focus:border-accent-blue font-mono"
              />
            </div>
            
            <div className="flex items-center gap-2 pt-6">
              <input
                type="checkbox"
                id="is_active_checkbox"
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
                className="w-4 h-4 rounded bg-bg-primary border-bg-border text-accent-blue focus:ring-0 focus:ring-offset-0"
              />
              <label htmlFor="is_active_checkbox" className="text-xs font-mono font-semibold uppercase text-text-primary cursor-pointer select-none">
                Rule Enabled
              </label>
            </div>
          </div>

          {/* Structured conditions */}
          <div className="border-t border-bg-border pt-3">
            <div className="flex justify-between items-center mb-2">
              <label className="block text-xs font-mono font-semibold uppercase text-text-secondary">Enforcement Conditions</label>
              <button
                type="button"
                onClick={() => setUseRawConditions(!useRawConditions)}
                className="text-[10px] text-accent-blue font-bold font-mono hover:underline"
              >
                {useRawConditions ? "Use Form Editor" : "Edit Raw JSON"}
              </button>
            </div>

            {useRawConditions ? (
              <textarea
                value={rawConditions}
                onChange={(e) => setRawConditions(e.target.value)}
                rows={5}
                className="w-full bg-bg-primary border border-bg-border rounded p-2 text-xs font-mono text-text-code focus:outline-none focus:border-accent-blue"
              />
            ) : (
              <div className="bg-bg-primary border border-bg-border rounded p-3 space-y-3">
                {ruleType === "VALIDATE_INPUT" && (
                  <>
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="block text-[10px] font-mono text-text-secondary mb-0.5">Arg Key Name</label>
                        <input
                          type="text"
                          value={validateParam}
                          onChange={(e) => setValidateParam(e.target.value)}
                          className="w-full bg-bg-surface border border-bg-border rounded px-2 py-1 text-xs text-text-primary font-mono focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-[10px] font-mono text-text-secondary mb-0.5">Path Prefix</label>
                        <input
                          type="text"
                          value={validateStartsWith}
                          onChange={(e) => setValidateStartsWith(e.target.value)}
                          className="w-full bg-bg-surface border border-bg-border rounded px-2 py-1 text-xs text-text-primary font-mono focus:outline-none"
                        />
                      </div>
                    </div>
                    <div>
                      <label className="block text-[10px] font-mono text-text-secondary mb-0.5">Regex Match Validation</label>
                      <input
                        type="text"
                        value={validateRegex}
                        onChange={(e) => setValidateRegex(e.target.value)}
                        className="w-full bg-bg-surface border border-bg-border rounded px-2 py-1 text-xs text-text-primary font-mono focus:outline-none"
                      />
                    </div>
                  </>
                )}

                {ruleType === "TOKEN_BUDGET" && (
                  <div>
                    <label className="block text-[10px] font-mono text-text-secondary mb-0.5">Max Tokens Allowed</label>
                    <input
                      type="number"
                      value={budgetMaxTokens}
                      onChange={(e) => setBudgetMaxTokens(Number(e.target.value))}
                      className="w-full bg-bg-surface border border-bg-border rounded px-2 py-1 text-xs text-text-primary font-mono focus:outline-none"
                    />
                  </div>
                )}

                {ruleType === "INTENT_BLOCK" && (
                  <div>
                    <label className="block text-[10px] font-mono text-text-secondary mb-0.5">Forbidden Intent Keywords (Comma-separated)</label>
                    <input
                      type="text"
                      value={intentKeywords}
                      onChange={(e) => setIntentKeywords(e.target.value)}
                      className="w-full bg-bg-surface border border-bg-border rounded px-2 py-1 text-xs text-text-primary focus:outline-none"
                    />
                  </div>
                )}

                {["BLOCK_TOOL", "REQUIRE_APPROVAL"].includes(ruleType) && (
                  <div className="flex items-center gap-1.5 text-text-secondary text-[11px] font-sans">
                    <AlertCircle className="w-3.5 h-3.5 text-accent-blue" />
                    <span>No special arguments validation needed. Triggers when the tool is selected.</span>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Footer Actions */}
          <div className="border-t border-bg-border pt-4 flex gap-2 justify-end bg-bg-surface">
            <button
              type="button"
              onClick={onCancel}
              className="px-4 py-2 border border-bg-border hover:bg-bg-elevated text-xs font-bold rounded text-text-primary transition"
            >
              Cancel
            </button>
            
            <button
              type="submit"
              className="px-4 py-2 bg-accent-blue hover:bg-accent-blue/90 border border-accent-blue text-xs font-bold rounded text-text-primary transition flex items-center gap-1"
            >
              <Save className="w-3.5 h-3.5" />
              Save Policy
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
export default PolicyEditor;
