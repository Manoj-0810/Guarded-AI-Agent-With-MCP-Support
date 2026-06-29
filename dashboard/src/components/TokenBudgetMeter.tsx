import React from "react";
import { Coins } from "lucide-react";

interface TokenBudgetMeterProps {
  tokensUsed: number;
  maxTokens?: number;
}

export const TokenBudgetMeter: React.FC<TokenBudgetMeterProps> = ({ tokensUsed, maxTokens = 50000 }) => {
  const percentage = Math.min((tokensUsed / maxTokens) * 100, 100);

  const getMeterColor = () => {
    if (percentage > 90) return "bg-decision-block shadow-[0_0_8px_#EF4444]";
    if (percentage > 70) return "bg-decision-pending shadow-[0_0_8px_#F59E0B]";
    return "bg-accent-blue shadow-[0_0_8px_#3B82F6]";
  };

  return (
    <div className="bg-bg-surface border border-bg-border rounded-lg p-4">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <Coins className="w-4 h-4 text-accent-blue" />
          <h3 className="text-sm font-semibold uppercase tracking-wider text-text-primary">Conversation Token Usage</h3>
        </div>
        <span className="text-xs font-mono font-bold text-text-primary">
          {tokensUsed.toLocaleString()} / {maxTokens.toLocaleString()}
        </span>
      </div>
      
      {/* Progress Bar */}
      <div className="w-full bg-bg-primary border border-bg-border h-2 rounded-full overflow-hidden">
        <div
          className={`h-full transition-all duration-500 ease-out ${getMeterColor()}`}
          style={{ width: `${percentage}%` }}
        />
      </div>

      <div className="flex justify-between items-center text-[10px] text-text-secondary mt-1 font-mono">
        <span>0%</span>
        {percentage > 70 && (
          <span className="text-decision-pending font-semibold animate-pulse">Budget Warning Threshold Exceeded</span>
        )}
        <span>100%</span>
      </div>
    </div>
  );
};
export default TokenBudgetMeter;
