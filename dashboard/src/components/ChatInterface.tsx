import React, { useState, useEffect, useRef } from "react";
import { Send, Bot, User, Cpu, ShieldCheck, ShieldAlert, Loader2, ChevronDown, ChevronUp } from "lucide-react";
import { getApiUrl } from "../lib/api";

interface Message {
  role: "user" | "assistant" | "tool" | "system";
  content: string;
  name?: string;
  function_calls?: Array<{ name: string; args: any }>;
  state?: string;
  is_error?: boolean;
}

interface ChatInterfaceProps {
  conversationId: string | null;
  agentState: string;
  activeTool: { name: string; args: any } | null;
  activeBlockReason: string | null;
  onSendMessage: (msg: string) => void;
  messages: Message[];
  onNewSession?: () => void;
  input: string;
  onInputChange: (val: string) => void;
}

export const ChatInterface: React.FC<ChatInterfaceProps> = ({
  conversationId,
  agentState,
  activeTool,
  activeBlockReason,
  onSendMessage,
  messages,
  onNewSession,
  input,
  onInputChange,
}) => {
  const [expandedTools, setExpandedTools] = useState<Record<number, boolean>>({});
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const isWorking = ["thinking", "tool_selected", "policy_check", "awaiting_approval", "executing"].includes(agentState);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, agentState]);

  const handleSend = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isWorking) return;
    onSendMessage(input.trim());
    onInputChange("");
  };

  const toggleToolExpand = (idx: number) => {
    setExpandedTools((prev) => ({ ...prev, [idx]: !prev[idx] }));
  };

  const getStateGlow = () => {
    switch (agentState) {
      case "thinking":
      case "executing":
        return "bg-accent-blue shadow-[0_0_8px_#3B82F6] animate-pulse";
      case "policy_check":
      case "awaiting_approval":
        return "bg-decision-pending shadow-[0_0_8px_#F59E0B] animate-pulse";
      case "blocked":
        return "bg-decision-block shadow-[0_0_8px_#EF4444]";
      case "done":
        return "bg-decision-allow shadow-[0_0_8px_#22C55E]";
      default:
        return "bg-text-muted";
    }
  };

  return (
    <div className="bg-bg-surface border border-bg-border rounded-lg h-full flex flex-col overflow-hidden">
      {/* Header */}
      <div className="border-b border-bg-border p-3 flex justify-between items-center bg-bg-surface">
        <div className="flex items-center gap-2">
          <Bot className="w-5 h-5 text-accent-blue" />
          <div>
            <h3 className="text-sm font-bold text-text-primary">Guardrail Agent Session</h3>
            <span className="text-[10px] font-mono text-text-secondary">
              ID: {conversationId ? conversationId.substring(0, 8) + "..." : "New Session"}
            </span>
          </div>
        </div>

        {/* State Indicator */}
        <div className="flex items-center gap-3">
          {conversationId && onNewSession && (
            <button
              type="button"
              onClick={() => {
                onInputChange("");
                onNewSession();
              }}
              className="text-[10px] uppercase font-mono font-bold tracking-wider px-2 py-1 border border-bg-border bg-bg-elevated hover:bg-bg-primary text-text-secondary hover:text-text-primary rounded transition"
            >
              New Session
            </button>
          )}

          <div className="flex items-center gap-2">
            <span className={`w-2 h-2 rounded-full ${getStateGlow()}`} />
            <span className="text-xs font-mono font-semibold uppercase tracking-wider text-text-secondary">
              {agentState}
            </span>
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center p-4">
            <Bot className="w-12 h-12 text-text-muted mb-3" />
            <h4 className="text-sm font-semibold text-text-primary">No Active Session</h4>
            <p className="text-xs text-text-secondary mt-1 max-w-[280px]">
              Ask a question or request a command. Every execution request is evaluated in real-time.
            </p>
          </div>
        ) : (
          messages.map((msg, idx) => {
            const isUser = msg.role === "user";
            
            if (msg.role === "tool") {
              const isExpanded = expandedTools[idx] || false;
              return (
                <div key={idx} className="bg-bg-primary border border-bg-border rounded-lg p-3 text-xs font-mono">
                  <div className="flex items-center justify-between cursor-pointer" onClick={() => toggleToolExpand(idx)}>
                    <div className="flex items-center gap-1.5 text-text-secondary">
                      <Cpu className="w-3.5 h-3.5 text-accent-blue" />
                      <span className="font-semibold text-text-primary">[{msg.name}] Output</span>
                    </div>
                    {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                  </div>
                  {isExpanded && (
                    <pre className="mt-2 text-text-code whitespace-pre-wrap leading-tight max-h-48 overflow-y-auto bg-bg-elevated p-2 border border-bg-border rounded">
                      {msg.content}
                    </pre>
                  )}
                </div>
              );
            }

            return (
              <div key={idx} className={`flex gap-3 max-w-[85%] ${isUser ? "ml-auto flex-row-reverse" : ""}`}>
                <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 border ${
                  isUser ? "bg-accent-blue/10 border-accent-blue/30 text-accent-blue" : "bg-bg-elevated border-bg-border text-text-primary"
                }`}>
                  {isUser ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
                </div>

                <div className={`rounded-lg p-3 text-sm ${
                  isUser ? "bg-accent-blue text-text-primary shadow-lg shadow-accent-blue/10" : "bg-bg-elevated text-text-primary border border-bg-border"
                }`}>
                  {/* Function Calls rendering */}
                  {msg.function_calls && msg.function_calls.map((call, cIdx) => (
                    <div key={cIdx} className="mb-2 p-2 bg-bg-primary border border-bg-border rounded text-xs font-mono text-text-code">
                      <div className="font-semibold text-text-primary">Tool Requested:</div>
                      <div className="mt-0.5 text-accent-blue">{call.name}</div>
                      <div className="mt-1 bg-bg-surface p-1 rounded text-[10px] text-text-secondary leading-none">
                        args: {JSON.stringify(call.args)}
                      </div>
                    </div>
                  ))}
                  <div className="whitespace-pre-line leading-relaxed">
                    {msg.content && msg.content.includes("Attempted to call undefined")
                      ? msg.content.replace("Attempted to call undefined with arguments undefined. ", "")
                      : msg.content}
                  </div>
                </div>
              </div>
            );
          })
        )}

        {/* Live tool evaluation card */}
        {isWorking && activeTool && (
          <div className="flex gap-3 max-w-[85%]">
            <div className="w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 bg-bg-elevated border border-bg-border text-text-primary">
              <Bot className="w-4 h-4 animate-pulse" />
            </div>
            
            <div className="bg-bg-elevated border border-bg-border rounded-lg p-3 w-full">
              <div className="p-2.5 bg-bg-primary border border-bg-border rounded text-xs font-mono">
                <div className="flex items-center justify-between mb-1.5">
                  <span className="font-semibold text-text-primary">Security Assessment</span>
                  {agentState === "policy_check" && (
                    <span className="flex items-center gap-1 text-[10px] text-decision-pending animate-pulse">
                      <Loader2 className="w-3 h-3 animate-spin" />
                      Policy Engine Checking
                    </span>
                  )}
                  {agentState === "awaiting_approval" && (
                    <span className="flex items-center gap-1 text-[10px] text-decision-pending">
                      <Loader2 className="w-3 h-3 animate-spin" />
                      Awaiting Reviewer
                    </span>
                  )}
                  {agentState === "executing" && (
                    <span className="flex items-center gap-1 text-[10px] text-decision-allow">
                      <Loader2 className="w-3 h-3 animate-spin" />
                      Executing Sandboxed
                    </span>
                  )}
                </div>

                <div className="text-text-code font-bold">{activeTool.name}</div>
                <div className="mt-1 bg-bg-surface p-1.5 rounded text-[10px] text-text-secondary leading-none max-h-20 overflow-y-auto">
                  {JSON.stringify(activeTool.args, null, 2)}
                </div>

                {agentState === "blocked" && (
                  <div className="mt-2 p-2 bg-decision-blockBg border border-decision-block/30 text-decision-block rounded flex gap-1.5 items-start">
                    <ShieldAlert className="w-4 h-4 mt-0.5 flex-shrink-0" />
                    <div>
                      <div className="font-bold uppercase tracking-wider text-[10px]">Access Blocked</div>
                      <div className="text-[11px] mt-0.5">{activeBlockReason || "Blocked by dynamic policy rule."}</div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Generic thinking loader */}
        {agentState === "thinking" && !activeTool && (
          <div className="flex gap-3 items-center">
            <div className="w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 bg-bg-elevated border border-bg-border text-text-primary">
              <Bot className="w-4 h-4 animate-spin text-accent-blue" />
            </div>
            <span className="text-xs font-mono text-text-secondary animate-pulse">Thinking...</span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <form onSubmit={handleSend} className="border-t border-bg-border p-3 flex gap-2 bg-bg-surface">
        <input
          type="text"
          value={input}
          onChange={(e) => onInputChange(e.target.value)}
          placeholder={isWorking ? "Agent is processing context..." : "Ask the agent or execute a script..."}
          disabled={isWorking}
          className="flex-1 bg-bg-primary border border-bg-border rounded px-3 py-2 text-sm text-text-primary placeholder-text-muted focus:outline-none focus:border-accent-blue disabled:opacity-50 disabled:cursor-not-allowed font-sans"
        />
        <button
          type="submit"
          disabled={!input.trim() || isWorking}
          className="bg-accent-blue border border-accent-blue hover:bg-accent-blue/90 text-text-primary px-4 py-2 rounded text-sm font-bold flex items-center gap-1.5 transition disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {isWorking ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <>
              <Send className="w-4 h-4" />
              Send
            </>
          )}
        </button>
      </form>
    </div>
  );
};
export default ChatInterface;
