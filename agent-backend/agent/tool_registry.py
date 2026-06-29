import logging
import asyncio
from typing import Dict, Callable, Coroutine, Optional
from mcp.types import Tool as MCPTool
from agent.mcp_client import MCPClientManager

logger = logging.getLogger(__name__)

class ToolRegistry:
    """
    Manages live discovery and auto-refresh of tools.
    Polls the MCPClientManager every 30 seconds.
    """
    def __init__(self, client_manager: MCPClientManager, ws_broadcast: Callable[[dict], Coroutine[None, None, None]]):
        self.client_manager = client_manager
        self.ws_broadcast = ws_broadcast
        self.tools: Dict[str, MCPTool] = {}
        self.poll_task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()

    def start_polling(self, interval_seconds: int = 30):
        self.poll_task = asyncio.create_task(self._poll_loop(interval_seconds))
        logger.info(f"Started tools registry discovery polling loop (every {interval_seconds}s)")

    def stop_polling(self):
        if self.poll_task:
            self.poll_task.cancel()
            logger.info("Stopped tools registry discovery polling.")

    async def _poll_loop(self, interval: int):
        while True:
            try:
                await self.refresh_tools()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in tools discovery loop: {e}", exc_info=True)
            await asyncio.sleep(interval)

    async def _refresh_tools_unsafe(self) -> Dict[str, MCPTool]:
        old_keys = set(self.tools.keys())
        discovered = await self.client_manager.discover_tools()
        new_keys = set(discovered.keys())
        
        # Check if any changes occurred
        if old_keys != new_keys:
            self.tools = discovered
            logger.info(f"Discovered new tools list. Total tools: {len(self.tools)}")
            # Emit WebSocket event
            await self.ws_broadcast({
                "event": "tools_refreshed",
                "tools": [
                    {
                        "name": name,
                        "description": t.description,
                        "inputSchema": t.inputSchema
                    }
                    for name, t in self.tools.items()
                ]
            })
        else:
            self.tools = discovered
        
        return self.tools

    async def refresh_tools(self) -> Dict[str, MCPTool]:
        async with self._lock:
            return await self._refresh_tools_unsafe()

    async def get_tools(self) -> Dict[str, MCPTool]:
        async with self._lock:
            # If empty, do a quick fetch
            if not self.tools:
                await self._refresh_tools_unsafe()
            return self.tools
