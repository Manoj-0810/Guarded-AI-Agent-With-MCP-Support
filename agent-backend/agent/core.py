import logging
import json
import asyncio
from datetime import datetime
from enum import Enum
from typing import AsyncIterator, Callable, List, Dict, Any, Coroutine, Optional
from google import genai
from google.genai import types

try:
    import tiktoken
    _encoding = tiktoken.get_encoding("cl100k_base")
except ImportError:
    _encoding = None

from policy.engine import PolicyEngine
from policy.models import PolicyDecision
from db.repositories.audit_repo import AuditRepository
from agent.mcp_client import MCPClientManager
from agent.tool_registry import ToolRegistry
from services.approval_service import ApprovalService
from services.budget_service import TokenBudgetService

logger = logging.getLogger(__name__)

class AgentState(str, Enum):
    IDLE = "idle"
    THINKING = "thinking"          # LLM processing
    TOOL_SELECTED = "tool_selected" # LLM returned tool_call
    POLICY_CHECK = "policy_check"   # PolicyEngine.evaluate() running
    BLOCKED = "blocked"             # Policy blocked the call
    AWAITING_APPROVAL = "awaiting_approval"  # Waiting for human
    EXECUTING = "executing"         # MCP executing
    TOOL_COMPLETE = "tool_complete" # MCP returned result
    DONE = "done"                   # LLM returned final text
    ERROR = "error"

class AgentEvent:
    def __init__(self, state: AgentState, data: Dict[str, Any]):
        self.state = state
        self.data = data

    def to_dict(self) -> Dict[str, Any]:
        return {
            "state": self.state.value,
            "timestamp": datetime.utcnow().isoformat(),
            **self.data
        }

class AgentLoop:
    """
    State machine for LLM + MCP tool-use loop.
    The only class that knows about both PolicyEngine and MCPClientManager.
    """
    def __init__(
        self,
        api_key: str,
        policy_engine: PolicyEngine,
        mcp_manager: MCPClientManager,
        tool_registry: ToolRegistry,
        session_factory: Any,
        approval_service: ApprovalService,
        budget_service: TokenBudgetService
    ):
        self.api_key = api_key
        self.policy_engine = policy_engine
        self.mcp_manager = mcp_manager
        self.tool_registry = tool_registry
        self.session_factory = session_factory
        self.approval_service = approval_service
        self.budget_service = budget_service
        
        # Configure Gemini
        self.genai_client = genai.Client(api_key=self.api_key)

    def _clean_schema(self, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Cleans JSON schema keys to match Gemini specifications."""
        clean = {}
        # Ensure type is present
        clean["type"] = schema.get("type", "OBJECT").upper()
        if "description" in schema:
            clean["description"] = schema["description"]
            
        if "properties" in schema:
            clean["properties"] = {}
            for k, v in schema["properties"].items():
                clean["properties"][k] = self._clean_schema(v)
                
        if "required" in schema:
            clean["required"] = schema["required"]
            
        # Remove unsupported types like nested arrays without items, or complex anyOf
        if "items" in schema:
            clean["items"] = self._clean_schema(schema["items"])
            
        return clean

    def _estimate_tokens(self, text_or_obj: Any) -> int:
        """Estimates token usage using tiktoken if available, else falls back to 4 chars/token."""
        if isinstance(text_or_obj, str):
            txt = text_or_obj
        else:
            try:
                txt = json.dumps(text_or_obj)
            except Exception:
                txt = ""
        
        if _encoding:
            try:
                return len(_encoding.encode(txt))
            except Exception:
                pass
        return len(txt) // 4

    async def run(
        self,
        conversation_id: str,
        messages: List[Dict[str, Any]], # List of {"role": "user"/"model"/"tool", "content": "..."}
        ws_broadcaster: Callable[[Dict[str, Any]], Coroutine[None, None, None]],
        disconnect_check: Optional[Callable[[], Coroutine[None, None, bool]]] = None,
        agent_id: Optional[str] = None
    ) -> AsyncIterator[AgentEvent]:
        import time
        from services.metrics import AGENT_LOOP_DURATION_SECONDS
        start_time = time.time()
        try:
            async for event in self._run_generator(
                conversation_id=conversation_id,
                messages=messages,
                ws_broadcaster=ws_broadcaster,
                disconnect_check=disconnect_check,
                agent_id=agent_id
            ):
                yield event
        finally:
            duration = time.time() - start_time
            AGENT_LOOP_DURATION_SECONDS.observe(duration)

    async def _run_generator(
        self,
        conversation_id: str,
        messages: List[Dict[str, Any]], # List of {"role": "user"/"model"/"tool", "content": "..."}
        ws_broadcaster: Callable[[Dict[str, Any]], Coroutine[None, None, None]],
        disconnect_check: Optional[Callable[[], Coroutine[None, None, bool]]] = None,
        agent_id: Optional[str] = None
    ) -> AsyncIterator[AgentEvent]:
        """
        Runs the full tool-use loop.
        Yields AgentEvent objects that are streamed to dashboard via SSE or WS.
        """
        loop_counter = 0
        max_loops = 10 # Prevent infinite loops
        
        while loop_counter < max_loops:
            if disconnect_check and await disconnect_check():
                logger.info("Client disconnected. Aborting agent run loop.")
                break
            loop_counter += 1
            
            # Emit THINKING event
            logger.info("Agent State: THINKING")
            await ws_broadcaster({"event": "state_changed", "state": AgentState.THINKING.value, "conversation_id": conversation_id})
            yield AgentEvent(AgentState.THINKING, {})

            # 1. Discover tools
            discovered_tools = await self.tool_registry.get_tools()
            
            # 2. Get current token budget usage
            current_tokens = await self.budget_service.get_tokens(conversation_id)

            # 3. Call LLM
            try:
                # Format messages for Gemini API using types.Content and types.Part
                contents = []
                for m in messages:
                    role = m["role"]
                    if role == "assistant":
                        role = "model"
                    elif role == "tool":
                        contents.append(
                            types.Content(
                                role="tool",
                                parts=[
                                    types.Part(
                                        function_response=types.FunctionResponse(
                                            name=m.get("name", "tool_call"),
                                            response={"result": m["content"]}
                                        )
                                    )
                                ]
                            )
                        )
                        continue
                    
                    # Handle text or function calls
                    parts = []
                    if "function_calls" in m:
                        for fc in m["function_calls"]:
                            parts.append(
                                types.Part(
                                    function_call=types.FunctionCall(
                                        name=fc["name"],
                                        args=fc["args"]
                                    )
                                )
                            )
                    if "content" in m and m["content"]:
                        parts.append(types.Part(text=m["content"]))
                    
                    if parts:
                        contents.append(types.Content(role=role, parts=parts))

                # Estimate input tokens
                input_tokens = self._estimate_tokens(contents)
                current_tokens = await self.budget_service.increment_tokens(conversation_id, input_tokens)

                # Format tool declarations for Gemini using google-genai types
                tools_list = []
                if discovered_tools:
                    declarations = []
                    for name, t in discovered_tools.items():
                        declarations.append(
                            types.FunctionDeclaration(
                                name=name,
                                description=t.description or f"Execute tool {name}",
                                parameters=self._clean_schema(t.inputSchema)
                            )
                        )
                    tools_list = [types.Tool(function_declarations=declarations)]

                # Initialize config
                config = types.GenerateContentConfig(
                    tools=tools_list if tools_list else None
                )
                
                # Make async API call natively with exponential backoff retry for transient errors
                max_retries = 5
                backoff_factor = 2
                initial_delay = 1.0 # seconds
                
                for attempt in range(max_retries):
                    try:
                        response = await self.genai_client.aio.models.generate_content(
                            model="gemini-2.5-flash",
                            contents=contents,
                            config=config
                        )
                        break
                    except Exception as e:
                        err_str = str(e)
                        is_transient = any(term in err_str for term in ["503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED"])
                        
                        if is_transient and attempt < max_retries - 1:
                            delay = initial_delay * (backoff_factor ** attempt)
                            logger.warning(
                                f"Gemini API returned transient error: {e}. "
                                f"Retrying in {delay:.2f}s... (Attempt {attempt + 1}/{max_retries})"
                            )
                            await asyncio.sleep(delay)
                        else:
                            raise e
                
                # Estimate output tokens
                output_tokens = self._estimate_tokens(response.text if response.text else str(response.candidates))
                current_tokens = await self.budget_service.increment_tokens(conversation_id, output_tokens)

            except Exception as e:
                logger.error(f"Error calling Gemini: {e}", exc_info=True)
                await ws_broadcaster({"event": "state_changed", "state": AgentState.ERROR.value, "error": str(e), "conversation_id": conversation_id})
                yield AgentEvent(AgentState.ERROR, {"error": str(e)})
                break

            # 4. Check if text response or function call
            # Let's inspect candidate parts for function calls
            function_calls = []
            if response.candidates and response.candidates[0].content.parts:
                for part in response.candidates[0].content.parts:
                    if part.function_call:
                        # Extract args
                        args = {}
                        if part.function_call.args:
                            # args is a Struct type
                            for k, v in part.function_call.args.items():
                                args[k] = v
                        function_calls.append({
                            "name": part.function_call.name,
                            "args": args
                        })

            if not function_calls:
                # Final text response
                final_text = response.text or ""
                messages.append({"role": "assistant", "content": final_text})
                
                await ws_broadcaster({
                    "event": "state_changed",
                    "state": AgentState.DONE.value,
                    "content": final_text,
                    "conversation_id": conversation_id
                })
                yield AgentEvent(AgentState.DONE, {"content": final_text})
                break

            # 5. Process all requested function calls
            # Record assistant call with all function requests in history
            messages.append({
                "role": "assistant",
                "content": "",
                "function_calls": [{"name": fc["name"], "args": fc["args"]} for fc in function_calls]
            })

            for fc in function_calls:
                tool_name = fc["name"]
                tool_args = fc["args"]

                logger.info(f"Agent State: TOOL_SELECTED ({tool_name})")
                await ws_broadcaster({
                    "event": "state_changed", 
                    "state": AgentState.TOOL_SELECTED.value, 
                    "tool_name": tool_name,
                    "tool_args": tool_args,
                    "conversation_id": conversation_id
                })
                yield AgentEvent(AgentState.TOOL_SELECTED, {"tool_name": tool_name, "tool_args": tool_args})

                # 6. Policy Check
                logger.info("Agent State: POLICY_CHECK")
                await ws_broadcaster({"event": "state_changed", "state": AgentState.POLICY_CHECK.value, "conversation_id": conversation_id})
                yield AgentEvent(AgentState.POLICY_CHECK, {})

                decision: PolicyDecision = await self.policy_engine.evaluate(
                    tool_name=tool_name,
                    tool_args=tool_args,
                    conversation_id=conversation_id,
                    message_history=messages[:-1], # pass history excluding the current turns
                    token_count=current_tokens,
                    agent_id=agent_id
                )

                try:
                    from services.metrics import POLICY_DECISIONS_TOTAL
                    POLICY_DECISIONS_TOTAL.labels(
                        decision=decision.decision,
                        tool_name=tool_name,
                        agent_id=agent_id or "global"
                    ).inc()
                except Exception as me:
                    logger.error(f"Error incrementing policy decisions metric: {me}")

                # BUG #1 Fix: Verify decision signature before executing tool or writing to audit log
                from policy.signer import verify_signature
                if not verify_signature(decision, self.policy_engine._secret_key):
                    logger.critical(f"Tamper detected! PolicyDecision signature verification failed for conversation {conversation_id}.")
                    await ws_broadcaster({
                        "event": "state_changed",
                        "state": AgentState.ERROR.value,
                        "error": "Decision signature invalid — tamper detected",
                        "conversation_id": conversation_id
                    })
                    yield AgentEvent(AgentState.ERROR, {"error": "Decision signature invalid — tamper detected"})
                    break

                # Save decision to audit repository using short-lived db session
                async with self.session_factory() as db:
                    audit_repo = AuditRepository(db)
                    audit_entry = await audit_repo.create_audit_entry(decision)

                # Emit decision event
                await ws_broadcaster({
                    "event": "audit_logged",
                    "conversation_id": conversation_id,
                    "audit_entry": {
                        "id": audit_entry.id,
                        "decision": decision.decision,
                        "tool_name": decision.tool_name,
                        "tool_args": decision.tool_args,
                        "block_reason": decision.block_reason,
                        "timestamp": audit_entry.created_at.isoformat(),
                        "entry_hash": audit_entry.entry_hash
                    }
                })

                # Handle states
                if decision.decision == "BLOCK":
                    logger.info(f"Agent State: BLOCKED ({decision.block_reason})")
                    await ws_broadcaster({
                        "event": "state_changed", 
                        "state": AgentState.BLOCKED.value, 
                        "reason": decision.block_reason,
                        "conversation_id": conversation_id,
                        "tool_name": tool_name,
                        "tool_args": tool_args
                    })
                    yield AgentEvent(AgentState.BLOCKED, {
                        "reason": decision.block_reason,
                        "tool_name": tool_name,
                        "tool_args": tool_args
                    })
                    
                    messages.append({
                        "role": "tool",
                        "name": tool_name,
                        "content": f"Error: Access denied by security policy: {decision.block_reason}"
                    })
                    continue

                elif decision.decision == "REQUIRE_APPROVAL":
                    req_id = decision.requires_approval_id
                    logger.info(f"Agent State: AWAITING_APPROVAL ({req_id})")
                    
                    # Create approval request
                    approval_req = await self.approval_service.create_request(
                        request_id=req_id,
                        conversation_id=conversation_id,
                        tool_name=tool_name,
                        tool_args=tool_args
                    )

                    await ws_broadcaster({
                        "event": "state_changed",
                        "state": AgentState.AWAITING_APPROVAL.value,
                        "approval_request": {
                            "id": approval_req.id,
                            "tool_name": approval_req.tool_name,
                            "tool_args": approval_req.tool_args,
                            "expires_at": approval_req.expires_at.isoformat()
                        },
                        "conversation_id": conversation_id
                    })
                    yield AgentEvent(AgentState.AWAITING_APPROVAL, {"approval_id": req_id})

                    # Poll and wait for approval decision
                    approved = await self.approval_service.wait_for_decision(req_id, disconnect_check)
                    
                    if not approved:
                        logger.info("Agent State: BLOCKED (User denied or timed out)")
                        await ws_broadcaster({
                            "event": "state_changed",
                            "state": AgentState.BLOCKED.value,
                            "reason": "Human approval denied or timed out",
                            "conversation_id": conversation_id,
                            "tool_name": tool_name,
                            "tool_args": tool_args
                        })
                        yield AgentEvent(AgentState.BLOCKED, {
                            "reason": "Human approval denied or timed out",
                            "tool_name": tool_name,
                            "tool_args": tool_args
                        })
                        
                        messages.append({
                            "role": "tool",
                            "name": tool_name,
                            "content": "Error: Reviewer rejected or timed out this execution request."
                        })
                        continue

                # If ALLOW or APPROVED
                logger.info(f"Agent State: EXECUTING ({tool_name})")
                await ws_broadcaster({"event": "state_changed", "state": AgentState.EXECUTING.value, "tool_name": tool_name, "conversation_id": conversation_id})
                yield AgentEvent(AgentState.EXECUTING, {"tool_name": tool_name})

                # Execute tool
                result = await self.mcp_manager.execute_tool(tool_name, tool_args)

                # Format tool outcome content
                error_val = result.get("isError", False)
                content_text = ""
                for item in result.get("content", []):
                    content_text += item.get("text", "")
                
                logger.info(f"Agent State: TOOL_COMPLETE. Error: {error_val}")
                await ws_broadcaster({
                    "event": "state_changed",
                    "state": AgentState.TOOL_COMPLETE.value,
                    "tool_name": tool_name,
                    "result": content_text,
                    "is_error": error_val,
                    "conversation_id": conversation_id
                })
                yield AgentEvent(AgentState.TOOL_COMPLETE, {"tool_name": tool_name, "result": content_text})

                # Add tool response to messages
                messages.append({
                    "role": "tool",
                    "name": tool_name,
                    "content": content_text
                })

        else:
            # Reached max loops limit
            err_msg = "Error: Maximum tool executions limit reached to prevent infinite loop."
            logger.warning(err_msg)
            await ws_broadcaster({"event": "state_changed", "state": AgentState.ERROR.value, "error": err_msg, "conversation_id": conversation_id})
            yield AgentEvent(AgentState.ERROR, {"error": err_msg})
