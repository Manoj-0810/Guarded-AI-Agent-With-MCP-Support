import React from "react";

interface DecisionBadgeProps {
  decision: "ALLOW" | "BLOCK" | "REQUIRE_APPROVAL" | "SIGNED" | "PENDING";
}

export const DecisionBadge: React.FC<DecisionBadgeProps> = ({ decision }) => {
  const getStyles = () => {
    switch (decision) {
      case "ALLOW":
        return "bg-decision-allowBg text-decision-allow border-decision-allow/30";
      case "BLOCK":
        return "bg-decision-blockBg text-decision-block border-decision-block/30";
      case "REQUIRE_APPROVAL":
      case "PENDING":
        return "bg-decision-pendingBg text-decision-pending border-decision-pending/30";
      case "SIGNED":
        return "bg-decision-signedBg text-decision-signed border-decision-signed/30";
      default:
        return "bg-bg-elevated text-text-secondary border-bg-border";
    }
  };

  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-mono font-semibold tracking-wider uppercase border ${getStyles()}`}
    >
      {decision === "REQUIRE_APPROVAL" ? "PENDING" : decision}
    </span>
  );
};
export default DecisionBadge;
