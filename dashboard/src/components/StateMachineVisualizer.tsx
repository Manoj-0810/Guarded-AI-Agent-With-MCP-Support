import React from "react";

interface NodeProps {
  id: string;
  label: string;
  x: number;
  y: number;
  isActive: boolean;
  isErrorState?: boolean;
  isBlockedState?: boolean;
  pulse?: boolean;
}

const StateNode: React.FC<NodeProps> = ({
  id,
  label,
  x,
  y,
  isActive,
  isErrorState = false,
  isBlockedState = false,
  pulse = false,
}) => {
  let baseColor = "bg-slate-800 border-slate-700 text-slate-400";
  let activeColor = "bg-blue-600 border-blue-400 text-white shadow-[0_0_15px_rgba(37,99,235,0.6)]";

  if (isErrorState) {
    activeColor = "bg-red-600 border-red-400 text-white shadow-[0_0_15px_rgba(220,38,38,0.6)]";
  } else if (isBlockedState) {
    activeColor = "bg-rose-700 border-rose-500 text-white shadow-[0_0_15px_rgba(190,24,74,0.6)]";
  } else if (id === "thinking" || id === "tool_selected" || id === "tool_complete") {
    activeColor = "bg-purple-600 border-purple-400 text-white shadow-[0_0_15px_rgba(147,51,234,0.6)]";
  } else if (id === "policy_check") {
    activeColor = "bg-amber-600 border-amber-400 text-white shadow-[0_0_15px_rgba(217,119,6,0.6)]";
  } else if (id === "awaiting_approval") {
    activeColor = "bg-orange-600 border-orange-400 text-white shadow-[0_0_15px_rgba(234,88,12,0.6)]";
  } else if (id === "executing") {
    activeColor = "bg-emerald-600 border-emerald-400 text-white shadow-[0_0_15px_rgba(5,150,105,0.6)]";
  } else if (id === "done") {
    activeColor = "bg-green-600 border-green-400 text-white shadow-[0_0_15px_rgba(22,163,74,0.6)]";
  }

  return (
    <g transform={`translate(${x}, ${y})`} className="transition-all duration-500">
      {/* Outer pulsing glow */}
      {isActive && (
        <circle
          r="38"
          fill="none"
          stroke={isErrorState || isBlockedState ? "#f43f5e" : "#818cf8"}
          strokeWidth="2"
          className="animate-ping opacity-25"
          style={{ animationDuration: "2s" }}
        />
      )}
      {/* Node circle */}
      <circle
        r="32"
        className={`stroke-[2px] transition-all duration-500 ${
          isActive ? (isErrorState || isBlockedState ? "fill-rose-950 stroke-rose-400" : "fill-slate-900 stroke-indigo-400") : "fill-slate-950 stroke-slate-800"
        }`}
      />
      {/* Inner status dot/glow */}
      {isActive && (
        <circle
          r="6"
          cy="-18"
          cx="0"
          className={`animate-pulse ${isErrorState || isBlockedState ? "fill-rose-500" : "fill-emerald-400"}`}
        />
      )}
      {/* Node label */}
      <text
        textAnchor="middle"
        alignmentBaseline="middle"
        className={`text-[9px] font-semibold tracking-wider transition-colors duration-500 ${
          isActive ? "fill-white font-bold" : "fill-slate-500"
        }`}
      >
        {label}
      </text>
    </g>
  );
};

interface ConnectionProps {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  isActive: boolean;
  isDashed?: boolean;
}

const ConnectionLine: React.FC<ConnectionProps> = ({ x1, y1, x2, y2, isActive, isDashed = false }) => {
  return (
    <g>
      <line
        x1={x1}
        y1={y1}
        x2={x2}
        y2={y2}
        className={`stroke-slate-900 stroke-[2px]`}
      />
      <line
        x1={x1}
        y1={y1}
        x2={x2}
        y2={y2}
        className={`transition-all duration-500 stroke-[2px] ${
          isActive
            ? "stroke-indigo-500 shadow-[0_0_8px_rgba(99,102,241,0.5)]"
            : "stroke-slate-800"
        }`}
        strokeDasharray={isDashed ? "4 4" : undefined}
      />
      {isActive && (
        <circle r="3" fill="#818cf8" className="animate-pulse">
          <animateMotion
            path={`M ${x1} ${y1} L ${x2} ${y2}`}
            dur="2s"
            repeatCount="indefinite"
          />
        </circle>
      )}
    </g>
  );
};

interface VisualizerProps {
  currentState: string;
}

export const StateMachineVisualizer: React.FC<VisualizerProps> = ({ currentState }) => {
  // Normalize states
  const state = currentState.toLowerCase();

  const isIdle = state === "idle";
  const isThinking = state === "thinking" || state === "tool_selected" || state === "tool_complete";
  const isPolicyCheck = state === "policy_check";
  const isAwaitingApproval = state === "awaiting_approval";
  const isExecuting = state === "executing";
  const isBlocked = state === "blocked";
  const isDone = state === "done";
  const isError = state === "error";

  // Coordinates
  const nodes = {
    idle: { x: 50, y: 100 },
    thinking: { x: 160, y: 100 },
    policyCheck: { x: 290, y: 100 },
    awaitingApproval: { x: 290, y: 30 },
    executing: { x: 420, y: 100 },
    blocked: { x: 290, y: 170 },
    done: { x: 530, y: 100 },
    error: { x: 50, y: 170 },
  };

  return (
    <div className="bg-slate-950 border border-slate-800/80 rounded-xl p-4 shadow-xl flex flex-col items-center">
      <div className="flex items-center justify-between w-full mb-3 px-2 border-b border-slate-900 pb-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-indigo-400 opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2 w-2 bg-indigo-500"></span>
          </span>
          Agent Runtime State Visualizer
        </span>
        <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-slate-900 border border-slate-800 text-indigo-400 font-bold uppercase">
          {currentState}
        </span>
      </div>

      <div className="w-full overflow-x-auto overflow-y-hidden flex justify-center py-2">
        <svg viewBox="0 0 580 200" className="w-full max-w-[580px] h-[200px]" style={{ minWidth: "500px" }}>
          {/* Connection Lines */}
          <ConnectionLine
            x1={nodes.idle.x}
            y1={nodes.idle.y}
            x2={nodes.thinking.x}
            y2={nodes.thinking.y}
            isActive={isThinking}
          />
          <ConnectionLine
            x1={nodes.thinking.x}
            y1={nodes.thinking.y}
            x2={nodes.policyCheck.x}
            y2={nodes.policyCheck.y}
            isActive={isPolicyCheck}
          />
          
          {/* Policy check outputs */}
          <ConnectionLine
            x1={nodes.policyCheck.x}
            y1={nodes.policyCheck.y}
            x2={nodes.awaitingApproval.x}
            y2={nodes.awaitingApproval.y}
            isActive={isAwaitingApproval}
            isDashed
          />
          <ConnectionLine
            x1={nodes.policyCheck.x}
            y1={nodes.policyCheck.y}
            x2={nodes.executing.x}
            y2={nodes.executing.y}
            isActive={isExecuting && !isAwaitingApproval}
          />
          <ConnectionLine
            x1={nodes.policyCheck.x}
            y1={nodes.policyCheck.y}
            x2={nodes.blocked.x}
            y2={nodes.blocked.y}
            isActive={isBlocked}
          />

          {/* Awaiting approval output */}
          <ConnectionLine
            x1={nodes.awaitingApproval.x}
            y1={nodes.awaitingApproval.y}
            x2={nodes.executing.x}
            y2={nodes.executing.y}
            isActive={isExecuting && isAwaitingApproval}
          />
          
          {/* Executing loopback to thinking */}
          <path
            d={`M ${nodes.executing.x} ${nodes.executing.y - 15} Q ${(nodes.executing.x + nodes.thinking.x) / 2} 40 ${nodes.thinking.x} ${nodes.thinking.y - 15}`}
            fill="none"
            className={`transition-all duration-500 stroke-[2px] ${
              state === "tool_complete" ? "stroke-indigo-500" : "stroke-transparent"
            }`}
            strokeDasharray="3 3"
          />

          <ConnectionLine
            x1={nodes.executing.x}
            y1={nodes.executing.y}
            x2={nodes.done.x}
            y2={nodes.done.y}
            isActive={isDone}
          />

          {/* Done loopback to idle */}
          <path
            d={`M ${nodes.done.x} ${nodes.done.y + 15} Q ${(nodes.done.x + nodes.idle.x) / 2} 185 ${nodes.idle.x} ${nodes.idle.y + 15}`}
            fill="none"
            className={`transition-all duration-500 stroke-[2px] ${
              isIdle && state !== "error" ? "stroke-slate-800" : "stroke-transparent"
            }`}
          />

          {/* Nodes */}
          <StateNode id="idle" label="IDLE" x={nodes.idle.x} y={nodes.idle.y} isActive={isIdle} />
          <StateNode id="thinking" label="THINK" x={nodes.thinking.x} y={nodes.thinking.y} isActive={isThinking} />
          <StateNode id="policy_check" label="SECURITY" x={nodes.policyCheck.x} y={nodes.policyCheck.y} isActive={isPolicyCheck} />
          <StateNode
            id="awaiting_approval"
            label="APPROVAL"
            x={nodes.awaitingApproval.x}
            y={nodes.awaitingApproval.y}
            isActive={isAwaitingApproval}
          />
          <StateNode id="executing" label="EXECUTE" x={nodes.executing.x} y={nodes.executing.y} isActive={isExecuting} />
          <StateNode
            id="blocked"
            label="BLOCKED"
            x={nodes.blocked.x}
            y={nodes.blocked.y}
            isActive={isBlocked}
            isBlockedState
          />
          <StateNode id="done" label="DONE" x={nodes.done.x} y={nodes.done.y} isActive={isDone} />
          <StateNode
            id="error"
            label="ERROR"
            x={nodes.error.x}
            y={nodes.error.y}
            isActive={isError}
            isErrorState
          />
        </svg>
      </div>
    </div>
  );
};
