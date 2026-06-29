import React from "react";
import { Shield, Settings, Trash2, ToggleLeft, ToggleRight, ArrowUpDown } from "lucide-react";
import { PolicyRule } from "../lib/types";

interface PolicyRuleCardProps {
  rule: PolicyRule;
  onToggle: (id: string) => void;
  onEdit: (rule: PolicyRule) => void;
  onDelete: (id: string) => void;
  dragHandleProps?: any;
}

export const PolicyRuleCard: React.FC<PolicyRuleCardProps> = ({
  rule,
  onToggle,
  onEdit,
  onDelete,
  dragHandleProps,
}) => {
  const getRuleTypeColor = (type: PolicyRule["rule_type"]) => {
    switch (type) {
      case "BLOCK_TOOL":
        return "bg-decision-blockBg text-decision-block border-decision-block/20";
      case "REQUIRE_APPROVAL":
        return "bg-decision-pendingBg text-decision-pending border-decision-pending/20";
      case "VALIDATE_INPUT":
        return "bg-accent-blueGlow text-accent-blue border-accent-blue/20";
      default:
        return "bg-bg-elevated text-text-secondary border-bg-border";
    }
  };

  return (
    <div
      className={`bg-bg-surface border border-bg-border rounded-lg p-4 flex gap-4 items-start ${
        !rule.is_active ? "opacity-60" : ""
      } hover:border-bg-border/80 transition`}
    >
      {/* Drag handle */}
      <div {...dragHandleProps} className="cursor-grab text-text-muted hover:text-text-secondary mt-1 flex-shrink-0">
        <ArrowUpDown className="w-4 h-4" />
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-sm font-bold text-text-primary truncate">{rule.name}</span>
          <span
            className={`text-[10px] font-mono font-semibold uppercase px-1.5 py-0.5 border rounded ${getRuleTypeColor(
              rule.rule_type
            )}`}
          >
            {rule.rule_type}
          </span>
          {rule.target_tool && (
            <span className="text-[10px] font-mono bg-bg-elevated border border-bg-border text-text-secondary px-1.5 py-0.5 rounded">
              tool: {rule.target_tool}
            </span>
          )}
          <span className="text-[10px] font-mono bg-decision-signedBg border border-decision-signed/20 text-decision-signed px-1.5 py-0.5 rounded">
            priority: {rule.priority}
          </span>
        </div>

        <p className="text-xs text-text-secondary mt-1.5 leading-relaxed">{rule.description}</p>

        {/* Conditions details */}
        {rule.conditions && Object.keys(rule.conditions).length > 0 && (
          <div className="mt-2.5 bg-bg-primary border border-bg-border rounded p-2 text-[10px] font-mono text-text-code">
            <div className="text-text-muted mb-0.5">Conditions:</div>
            <pre className="whitespace-pre-wrap leading-tight">{JSON.stringify(rule.conditions, null, 2)}</pre>
          </div>
        )}
      </div>

      {/* Actions */}
      <div className="flex items-center gap-2 flex-shrink-0">
        {/* Toggle */}
        <button
          onClick={() => onToggle(rule.id)}
          className={`p-1.5 rounded hover:bg-bg-elevated text-text-secondary hover:text-text-primary`}
          title={rule.is_active ? "Deactivate Rule" : "Activate Rule"}
        >
          {rule.is_active ? (
            <ToggleRight className="w-5 h-5 text-decision-allow" />
          ) : (
            <ToggleLeft className="w-5 h-5 text-text-muted" />
          )}
        </button>

        {/* Edit */}
        <button
          onClick={() => onEdit(rule)}
          className="p-1.5 rounded hover:bg-bg-elevated text-text-secondary hover:text-accent-blue"
          title="Edit Rule"
        >
          <Settings className="w-4 h-4" />
        </button>

        {/* Delete */}
        <button
          onClick={() => onDelete(rule.id)}
          className="p-1.5 rounded hover:bg-bg-elevated text-text-secondary hover:text-decision-block"
          title="Delete Rule"
        >
          <Trash2 className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
export default PolicyRuleCard;
