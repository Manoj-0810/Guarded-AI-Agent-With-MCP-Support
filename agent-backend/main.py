import os
import logging
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

# Database and Repositories
from db.database import engine, Base, SessionLocal
from db.repositories.audit_repo import AuditRepository

# Policy and Services
from policy.engine import PolicyEngine
from services.pubsub_service import subscribe_policy_updates
from services.approval_service import ApprovalService
from services.budget_service import TokenBudgetService

# Agent and MCP
from agent.mcp_client import MCPClientManager, MCPServerConfig
from agent.tool_registry import ToolRegistry

# Routers
from api import chat, policy, audit, approvals, mcp, ws

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("ArmorIQ")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    logger.info("Running database migrations...")
    def run_migrations():
        from alembic.config import Config
        from alembic import command
        current_dir = os.path.dirname(os.path.abspath(__file__))
        ini_path = os.path.join(current_dir, "alembic.ini")
        cfg = Config(ini_path)
        # Set SQLAlchemy URL dynamically
        db_url = os.getenv("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@db:5432/armoriq")
        cfg.set_main_option("sqlalchemy.url", db_url)
        command.upgrade(cfg, "head")

    try:
        await asyncio.to_thread(run_migrations)
        logger.info("Database migrations applied successfully.")
    except Exception as e:
        logger.error(f"Error applying migrations on startup: {e}", exc_info=True)
        # Fallback to create_all if migrations fail, for safety and resiliency
        logger.info("Falling back to Base.metadata.create_all...")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Fallback database initialization completed.")

    # 1. Redis Connection
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    redis_client = Redis.from_url(redis_url, decode_responses=True)
    app.state.redis = redis_client
    logger.info(f"Connected to Redis at {redis_url}")

    # 2. Key/Secrets Configuration
    app.state.api_key = os.getenv("GEMINI_API_KEY", "")
    secret_key = os.getenv("POLICY_SECRET_KEY", "super_secret_hmac_key_change_me_in_production")
    app.state.SessionLocal = SessionLocal

    # 3. Policy Engine
    engine_instance = PolicyEngine(
        session_factory=SessionLocal,
        redis_client=redis_client,
        secret_key=secret_key
    )
    await engine_instance.reload_rules()
    app.state.policy_engine = engine_instance

    # 4. Redis Repos and Services singletons
    app.state.approval_service = ApprovalService(redis_client)
    app.state.budget_service = TokenBudgetService(redis_client)

    # 5. MCP Client Manager & Servers
    mcp_manager = MCPClientManager()
    app.state.mcp_manager = mcp_manager

    # Define VaultMCP paths depending on environment (Docker vs Local Windows)
    if os.path.exists("/app/vault-mcp/server.py"):
        vault_cmd = ["python", "/app/vault-mcp/server.py"]
    else:
        import sys
        current_dir = os.path.dirname(os.path.abspath(__file__))
        vault_path = os.path.abspath(os.path.join(current_dir, "../vault-mcp/server.py"))
        vault_cmd = [sys.executable, vault_path]

    # Add servers
    await mcp_manager.add_server(MCPServerConfig(
        name="vault",
        transport="stdio",
        command=vault_cmd,
        env={"VAULT_SANDBOX_DIR": os.getenv("VAULT_SANDBOX_DIR", "/vault/sandbox/")}
    ))

    await mcp_manager.add_server(MCPServerConfig(
        name="context7",
        transport="sse",
        url="https://mcp.context7.com/mcp"
    ))

    # 6. Tool Registry
    registry = ToolRegistry(mcp_manager, ws.manager.broadcast)
    await registry.refresh_tools()
    registry.start_polling(interval_seconds=30)
    app.state.tool_registry = registry

    # 7. Start Redis Pub/Sub Policy Hot-Reload subscription task
    # Background task that listens to channel and reloads engine rules
    pubsub_task = asyncio.create_task(
        subscribe_policy_updates(
            policy_engine=app.state.policy_engine,
            redis=redis_client,
            ws_broadcast=ws.manager.broadcast
        )
    )

    yield
    # --- Shutdown ---
    logger.info("Stopping servers and background tasks...")
    registry.stop_polling()
    pubsub_task.cancel()
    await mcp_manager.close_all()
    await redis_client.close()
    await engine.dispose()
    logger.info("Shutdown sequence completed.")

from api.limiter import limiter
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(
    title="ArmorIQ Guarded AI Agent",
    description="Enterprise API Agent security enforcement layer",
    version="1.0.0",
    lifespan=lifespan
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Instrument and expose /metrics endpoint
Instrumentator().instrument(app).expose(app, endpoint="/metrics")

# Enable CORS for Next.js app
origins_str = os.getenv("CORS_ORIGINS", "http://localhost:3000")
origins = [o.strip() for o in origins_str.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(chat.router)
app.include_router(policy.router)
app.include_router(audit.router)
app.include_router(approvals.router)
app.include_router(mcp.router)
app.include_router(ws.router)

@app.get("/healthz")
async def healthz():
    return {"status": "healthy"}
