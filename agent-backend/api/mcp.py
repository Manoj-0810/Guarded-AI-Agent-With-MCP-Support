from typing import List, Dict, Any
from fastapi import APIRouter, Depends, Request
from api.limiter import limiter

router = APIRouter(prefix="/api/mcp", tags=["mcp"])

def get_mcp_manager(request: Request):
    return request.app.state.mcp_manager

def get_tool_registry(request: Request):
    return request.app.state.tool_registry

@router.get("/servers", response_model=List[Dict[str, Any]])
@limiter.limit("100/minute")
async def list_servers(request: Request, mcp_manager = Depends(get_mcp_manager)):
    health = mcp_manager.get_server_health()
    configs = mcp_manager.configs
    
    return [
        {
            "name": name,
            "transport": cfg.transport,
            "url": cfg.url,
            "command": cfg.command,
            "health": health.get(name, "DOWN")
        }
        for name, cfg in configs.items()
    ]

@router.get("/tools", response_model=List[Dict[str, Any]])
@limiter.limit("100/minute")
async def list_tools(request: Request, registry = Depends(get_tool_registry)):
    tools = await registry.get_tools()
    return [
        {
            "name": name,
            "description": t.description,
            "inputSchema": t.inputSchema
        }
        for name, t in tools.items()
    ]
