"use client";

import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from "react";
import api, { getApiUrl } from "../lib/api";
import useAgentEvents from "../hooks/useAgentEvents";
import { MCPServer, AuditEntry } from "../lib/types";

export interface Message {
  role: "user" | "assistant" | "tool" | "system";
  content: string;
  name?: string;
  function_calls?: Array<{ name: string; args: any }>;
  state?: string;
  is_error?: boolean;
  token_count?: number;
}

interface AgentContextType {
  conversationId: string | null;
  messages: Message[];
  agentState: string;
  activeTool: { name: string; args: any } | null;
  activeBlockReason: string | null;
  servers: MCPServer[];
  auditLogs: AuditEntry[];
  tokensUsed: number;
  input: string;
  setInput: (val: string) => void;
  wsConnected: boolean;
  sendMessage: (content: string) => Promise<void>;
  handleNewSession: () => void;
  fetchData: () => Promise<void>;
}

const AgentContext = createContext<AgentContextType | undefined>(undefined);

export const AgentProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [agentState, setAgentState] = useState<string>("idle");
  const [activeTool, setActiveTool] = useState<{ name: string; args: any } | null>(null);
  const [activeBlockReason, setActiveBlockReason] = useState<string | null>(null);
  const [servers, setServers] = useState<MCPServer[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditEntry[]>([]);
  const [tokensUsed, setTokensUsed] = useState<number>(0);
  const [input, setInputState] = useState("");

  const conversationIdRef = useRef<string | null>(null);

  // Keep ref in sync
  useEffect(() => {
    conversationIdRef.current = conversationId;
  }, [conversationId]);

  // Load input draft from localStorage on client side mount
  useEffect(() => {
    const storedInput = localStorage.getItem("armoriq_draft_input");
    if (storedInput) {
      setInputState(storedInput);
    }
  }, []);

  const setInput = (val: string) => {
    setInputState(val);
    if (val) {
      localStorage.setItem("armoriq_draft_input", val);
    } else {
      localStorage.removeItem("armoriq_draft_input");
    }
  };

  // Initial and refreshed data fetch
  const fetchData = useCallback(async () => {
    try {
      const srvs = await api.listMCPServers();
      setServers(srvs);

      const logsResp = await api.listAuditLogs(15);
      setAuditLogs(logsResp.entries);
    } catch (err) {
      console.error("Failed to load initial metrics in context:", err);
    }
  }, []);

  // Hydrate conversation messages on mount or id change
  useEffect(() => {
    fetchData();
    const storedConvId = localStorage.getItem("armoriq_conversation_id");
    if (storedConvId) {
      setConversationId(storedConvId);
      api.getConversationMessages(storedConvId)
        .then((msgs) => {
          setMessages(msgs);
          const totalTokens = msgs.reduce((acc, m) => acc + (m.token_count || 0), 0);
          setTokensUsed(totalTokens);
        })
        .catch((err) => {
          console.error("Failed to load stored conversation in context:", err);
          localStorage.removeItem("armoriq_conversation_id");
          setConversationId(null);
        });
    }
  }, [fetchData]);

  const handleNewSession = () => {
    setConversationId(null);
    setMessages([]);
    setTokensUsed(0);
    setAgentState("idle");
    setActiveTool(null);
    setActiveBlockReason(null);
    localStorage.removeItem("armoriq_conversation_id");
    localStorage.removeItem("armoriq_draft_input");
    setInputState("");
  };

  // Stable WebSocket event handler using a ref for conversation ID
  const handleWebSocketEvent = useCallback((event: any) => {
    console.log("WebSocket event received in context:", event);
    
    if (event.event === "audit_logged" && event.audit_entry) {
      const newEntry: AuditEntry = {
        id: event.audit_entry.id,
        decision: {
          decision: event.audit_entry.decision,
          tool_name: event.audit_entry.tool_name,
          tool_args: event.audit_entry.tool_args,
          block_reason: event.audit_entry.block_reason,
          conversation_id: event.conversation_id || "",
          applied_rules: [],
          requires_approval_id: null,
          token_count: 0,
          timestamp: event.audit_entry.timestamp,
          signature: "",
          rules_hash: "",
        },
        previous_hash: "",
        entry_hash: event.audit_entry.entry_hash,
        created_at: event.audit_entry.timestamp,
      };
      setAuditLogs((prev) => [newEntry, ...prev.slice(0, 19)]);
    }

    if (event.event === "state_changed" && event.conversation_id === conversationIdRef.current) {
      setAgentState(event.state);
      
      if (event.state === "tool_selected") {
        setActiveTool({ name: event.tool_name, args: event.tool_args });
        setActiveBlockReason(null);
      } else if (event.state === "blocked") {
        setActiveBlockReason(event.reason);
      } else if (event.state === "executing") {
        setActiveBlockReason(null);
      } else if (event.state === "done") {
        setActiveTool(null);
        setActiveBlockReason(null);
      }
    }

    if (event.event === "tools_refreshed") {
      fetchData();
    }
  }, [fetchData]);

  const wsConnected = useAgentEvents(handleWebSocketEvent);

  // Run chat message with SSE streaming reader inside the provider
  const sendMessage = async (content: string) => {
    const userMsg: Message = { role: "user", content };
    setMessages((prev) => [...prev, userMsg]);
    setAgentState("thinking");
    setActiveTool(null);
    setActiveBlockReason(null);

    let currentConvId = conversationIdRef.current;

    try {
      const res = await api.create_chat_message(currentConvId, content);
      if (!currentConvId) {
        currentConvId = res.conversation_id;
        setConversationId(currentConvId);
        localStorage.setItem("armoriq_conversation_id", currentConvId);
      }

      const streamUrl = `${getApiUrl()}/api/chat/${currentConvId}/stream`;
      const response = await fetch(streamUrl);
      const reader = response.body?.getReader();
      if (!reader) throw new Error("Failed to initialize stream reader");

      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const dataStr = line.substring(6);
            try {
              const eventData = JSON.parse(dataStr);
              setAgentState(eventData.state);

              if (eventData.token_count) {
                setTokensUsed(eventData.token_count);
              }

              if (eventData.state === "tool_selected") {
                setActiveTool({ name: eventData.tool_name, args: eventData.tool_args });
              } else if (eventData.state === "blocked") {
                setActiveBlockReason(eventData.reason);
                setMessages((prev) => [
                  ...prev,
                  {
                    role: "assistant",
                    content: eventData.tool_name
                      ? `[Security Block]: Attempted to call ${eventData.tool_name} with arguments ${JSON.stringify(
                          eventData.tool_args
                        )}. Blocked due to: ${eventData.reason}`
                      : `[Security Block]: Request was blocked. Reason: ${eventData.reason}`,
                    is_error: true,
                  },
                ]);
              } else if (eventData.state === "tool_complete") {
                setMessages((prev) => [
                  ...prev,
                  {
                    role: "tool",
                    name: eventData.tool_name,
                    content: eventData.result,
                  },
                ]);
                setActiveTool(null);
              } else if (eventData.state === "done") {
                setMessages((prev) => [
                  ...prev,
                  {
                    role: "assistant",
                    content: eventData.content,
                  },
                ]);
                setAgentState("idle");
                setActiveTool(null);
              } else if (eventData.state === "error") {
                setMessages((prev) => [
                  ...prev,
                  {
                    role: "assistant",
                    content: `Error: ${eventData.error || "An unknown error occurred during execution."}`,
                    is_error: true,
                  },
                ]);
                setAgentState("error");
                setActiveTool(null);
              }
            } catch (e) {
              console.error("Error parsing stream chunk:", e);
            }
          }
        }
      }
      
      await fetchData();

    } catch (err: any) {
      console.error("Error in chat execution:", err);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Error executing request: ${err.message || "Internal network failure"}`,
          is_error: true,
        },
      ]);
      setAgentState("error");
    }
  };

  return (
    <AgentContext.Provider
      value={{
        conversationId,
        messages,
        agentState,
        activeTool,
        activeBlockReason,
        servers,
        auditLogs,
        tokensUsed,
        input,
        setInput,
        wsConnected,
        sendMessage,
        handleNewSession,
        fetchData,
      }}
    >
      {children}
    </AgentContext.Provider>
  );
};

export const useAgent = () => {
  const context = useContext(AgentContext);
  if (context === undefined) {
    throw new Error("useAgent must be used within an AgentProvider");
  }
  return context;
};
