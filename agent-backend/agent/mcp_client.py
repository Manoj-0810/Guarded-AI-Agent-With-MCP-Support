import os
import time
import logging
import asyncio
from typing import Literal, List, Dict, Any, Optional
from pydantic import BaseModel, Field
from mcp import ClientSession
from mcp.types import Tool as MCPTool

logger = logging.getLogger(__name__)

class MCPServerConfig(BaseModel):
    name: str
    transport: Literal["stdio", "sse"]
    command: Optional[List[str]] = None     # For stdio
    url: Optional[str] = None               # For SSE
    env: Dict[str, str] = Field(default_factory=dict)

class CircuitBreaker:
    def __init__(self, failure_threshold: int = 3, recovery_timeout: int = 30, backoff: List[int] = [1, 2, 4, 8, 16, 30]):
        self.state: Literal["closed", "open", "half_open"] = "closed"
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.backoff_schedule = backoff
        self.failure_count = 0
        self.last_failure_time = 0.0

    def record_success(self):
        self.failure_count = 0
        self.state = "closed"

    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = "open"
            logger.warning(f"Circuit breaker tripped to OPEN state after {self.failure_count} failures.")

    def can_execute(self) -> bool:
        if self.state == "closed":
            return True
        
        now = time.time()
        if self.state == "open":
            # Calculate backoff based on number of failures beyond threshold
            idx = min(self.failure_count - self.failure_threshold, len(self.backoff_schedule) - 1)
            timeout = self.backoff_schedule[idx] if idx >= 0 else self.recovery_timeout
            
            if now - self.last_failure_time > timeout:
                self.state = "half_open"
                logger.info("Circuit breaker entered HALF_OPEN state. Testing connection.")
                return True
            return False
            
        if self.state == "half_open":
            return True
            
        return False

class MCPClientManager:
    """
    Manages connections to multiple MCP servers.
    Handles stdio (VaultMCP) and SSE (Context7) transports simultaneously.
    Auto-recovers from crashes. Exposes merged tool registry.
    """
    def __init__(self):
        self.configs: Dict[str, MCPServerConfig] = {}
        self.sessions: Dict[str, ClientSession] = {}
        self.breakers: Dict[str, CircuitBreaker] = {}
        self.health: Dict[str, Literal["HEALTHY", "DEGRADED", "DOWN"]] = {}
        self.tasks: Dict[str, asyncio.Task] = {}
        self._lock = asyncio.Lock()

    async def add_server(self, config: MCPServerConfig) -> None:
        """Hot-adds a server and attempts connection in background."""
        async with self._lock:
            self.configs[config.name] = config
            self.breakers[config.name] = CircuitBreaker()
            self.health[config.name] = "DOWN"
            try:
                from services.metrics import MCP_SERVER_HEALTH
                MCP_SERVER_HEALTH.labels(server_name=config.name).set(0)
            except Exception:
                pass
            
            # Cancel existing task if any
            if config.name in self.tasks:
                self.tasks[config.name].cancel()
                
            self.tasks[config.name] = asyncio.create_task(self._maintain_connection(config))
            logger.info(f"Registered MCP server: {config.name} ({config.transport} transport)")

    async def _maintain_connection(self, config: MCPServerConfig):
        """Asynchronously maintains a persistent session, reconnecting on failure."""
        while True:
            try:
                breaker = self.breakers[config.name]
                if not breaker.can_execute():
                    await asyncio.sleep(5)
                    continue

                logger.info(f"Connecting to MCP server: {config.name} via {config.transport}...")
                
                if config.transport == "stdio":
                    from mcp.client.stdio import stdio_client, StdioServerParameters
                    
                    if not config.command:
                        raise ValueError(f"Command not configured for stdio server {config.name}")
                        
                    params = StdioServerParameters(
                        command=config.command[0],
                        args=config.command[1:],
                        env={**os.environ, **config.env}
                    )
                    
                    async with stdio_client(params) as (read_stream, write_stream):
                        async with ClientSession(read_stream, write_stream) as session:
                            await session.initialize()
                            async with self._lock:
                                self.sessions[config.name] = session
                                self.health[config.name] = "HEALTHY"
                                breaker.record_success()
                                try:
                                    from services.metrics import MCP_SERVER_HEALTH
                                    MCP_SERVER_HEALTH.labels(server_name=config.name).set(1)
                                except Exception:
                                    pass
                            logger.info(f"Connected to stdio MCP server: {config.name}")
                            
                            # Keep session alive
                            while True:
                                await asyncio.sleep(1)
                                
                elif config.transport == "sse":
                    from mcp.client.sse import sse_client
                    
                    if not config.url:
                        raise ValueError(f"URL not configured for SSE server {config.name}")
                        
                    async with sse_client(config.url) as (read_stream, write_stream):
                        async with ClientSession(read_stream, write_stream) as session:
                            await session.initialize()
                            async with self._lock:
                                self.sessions[config.name] = session
                                self.health[config.name] = "HEALTHY"
                                breaker.record_success()
                                try:
                                    from services.metrics import MCP_SERVER_HEALTH
                                    MCP_SERVER_HEALTH.labels(server_name=config.name).set(1)
                                except Exception:
                                    pass
                            logger.info(f"Connected to SSE MCP server: {config.name}")
                            
                            # Keep session alive
                            while True:
                                await asyncio.sleep(1)
                                
            except asyncio.CancelledError:
                logger.info(f"Connection task cancelled for server: {config.name}")
                break
            except Exception as e:
                logger.error(f"Error maintaining connection to {config.name}: {e}")
                async with self._lock:
                    h_state = "DEGRADED" if self.breakers[config.name].failure_count < 3 else "DOWN"
                    self.health[config.name] = h_state
                    self.breakers[config.name].record_failure()
                    try:
                        from services.metrics import MCP_SERVER_HEALTH
                        val = 0.5 if h_state == "DEGRADED" else 0.0
                        MCP_SERVER_HEALTH.labels(server_name=config.name).set(val)
                    except Exception:
                        pass
                    if config.name in self.sessions:
                        del self.sessions[config.name]
                # Wait before trying again
                await asyncio.sleep(10)

    async def discover_tools(self) -> Dict[str, MCPTool]:
        """
        Merge tool lists from all healthy servers.
        Prefix tools with server name to avoid collisions:
        context7__resolve-library-id, vault__vault_read_file, etc.
        """
        merged_tools = {}
        async with self._lock:
            sessions_snapshot = list(self.sessions.items())

        for name, session in sessions_snapshot:
            async with self._lock:
                breaker = self.breakers.get(name)
            
            # Only discover from servers with closed breakers / healthy
            if breaker and breaker.state == "open":
                continue
                
            try:
                # Make the I/O call outside the lock
                tools_resp = await session.list_tools()
                tools_list = getattr(tools_resp, "tools", [])
                for t in tools_list:
                    prefixed_name = f"{name}__{t.name}"
                    tool_copy = MCPTool(
                        name=prefixed_name,
                        description=t.description,
                        inputSchema=t.inputSchema
                    )
                    merged_tools[prefixed_name] = tool_copy
            except Exception as e:
                logger.error(f"Failed to list tools for server {name}: {e}")
                async with self._lock:
                    self.health[name] = "DEGRADED"
                    self.breakers[name].record_failure()
                    try:
                        from services.metrics import MCP_SERVER_HEALTH
                        MCP_SERVER_HEALTH.labels(server_name=name).set(0.5)
                    except Exception:
                        pass
        return merged_tools

    async def execute_tool(self, tool_name: str, args: dict) -> Dict[str, Any]:
        """
        Route to correct server. On server failure:
        - Increment failure counter
        - After 3 failures: mark DEGRADED, start exponential backoff
        - Return graceful error result (not exception)
        """
        if "__" not in tool_name:
            return {"isError": True, "content": [{"type": "text", "text": f"Invalid tool format: {tool_name}"}]}

        server_name, original_tool_name = tool_name.split("__", 1)
        
        async with self._lock:
            session = self.sessions.get(server_name)
            breaker = self.breakers.get(server_name)
            
        if not session or not breaker:
            return {"isError": True, "content": [{"type": "text", "text": f"Server {server_name} is offline or not configured."}]}

        if not breaker.can_execute():
            return {"isError": True, "content": [{"type": "text", "text": f"Circuit breaker is OPEN for server {server_name}."}]}

        try:
            # Call tool
            logger.info(f"Executing tool {original_tool_name} on server {server_name} with args: {args}")
            res = await session.call_tool(original_tool_name, arguments=args)
            breaker.record_success()
            
            # call_tool returns CallToolResult. Let's serialize the contents
            content_list = []
            for c in getattr(res, "content", []):
                # c has type and text/data
                content_list.append({
                    "type": getattr(c, "type", "text"),
                    "text": getattr(c, "text", "")
                })
            
            return {
                "isError": getattr(res, "isError", False),
                "content": content_list
            }
        except Exception as e:
            logger.error(f"Failed to execute tool {original_tool_name} on server {server_name}: {e}", exc_info=True)
            async with self._lock:
                breaker.record_failure()
                h_state = "DEGRADED" if breaker.failure_count < 3 else "DOWN"
                self.health[server_name] = h_state
                try:
                    from services.metrics import MCP_SERVER_HEALTH
                    val = 0.5 if h_state == "DEGRADED" else 0.0
                    MCP_SERVER_HEALTH.labels(server_name=server_name).set(val)
                except Exception:
                    pass
            return {
                "isError": True,
                "content": [{"type": "text", "text": f"Execution error on server {server_name}: {str(e)}"}]
            }

    def get_server_health(self) -> Dict[str, str]:
        """Returns health status for each server (HEALTHY/DEGRADED/DOWN)"""
        return {name: self.health.get(name, "DOWN") for name in self.configs}

    async def close_all(self):
        """Close all connections."""
        async with self._lock:
            for name, task in list(self.tasks.items()):
                task.cancel()
            self.tasks.clear()
            self.sessions.clear()
