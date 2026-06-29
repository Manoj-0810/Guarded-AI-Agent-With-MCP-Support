import os
import pytest

# Default to localhost if not specified in environment
if "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = "postgresql+asyncpg://postgres:postgres@localhost:5432/armoriq"
if "REDIS_URL" not in os.environ:
    os.environ["REDIS_URL"] = "redis://localhost:6379/0"

integration_only = pytest.mark.skipif(
    os.getenv("INTEGRATION_TESTS") != "1",
    reason="Requires live DB/Redis. Set INTEGRATION_TESTS=1 to run."
)

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch

# Monkeypatch MCP connection manager to prevent external socket/process spawning in test suite
from agent.mcp_client import MCPClientManager

async def dummy_maintain_connection(self, config):
    # Dummy connection maintaining method
    self.health[config.name] = "HEALTHY"
    
MCPClientManager._maintain_connection = dummy_maintain_connection

from main import app
from policy.models import RuleType

@integration_only
@pytest.mark.integration
def test_healthz():
    with TestClient(app) as client:
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}

@integration_only
@pytest.mark.integration
def test_policy_auth_protection():
    with TestClient(app) as client:
        # Attempting to fetch rules without X-API-Key should return 401
        response = client.get("/api/policy/rules")
        assert response.status_code == 401

        # Attempting with invalid key should return 401
        response = client.get("/api/policy/rules", headers={"X-API-Key": "invalid_key"})
        assert response.status_code == 401

        # Succeeds with correct API key
        admin_key = os.getenv("ADMIN_API_KEY", "admin_secret_key_change_me")
        response = client.get("/api/policy/rules", headers={"X-API-Key": admin_key})
        assert response.status_code == 200

@integration_only
@pytest.mark.integration
def test_policy_simulation_endpoint():
    with TestClient(app) as client:
        # Simulate a tool call that is allowed (since there are no active rules matching it by default)
        admin_key = os.getenv("ADMIN_API_KEY", "admin_secret_key_change_me")
        sim_payload = {
            "tool_name": "vault__vault_read_file",
            "tool_args": {"path": "/vault/sandbox/allowed_file.txt"},
            "token_count": 100,
            "message_history": []
        }
        
        response = client.post(
            "/api/policy/simulate",
            json=sim_payload,
            headers={"X-API-Key": admin_key}
        )
        assert response.status_code == 200
        data = response.json()
        assert "decision" in data
        assert data["decision"] == "ALLOW"
        assert data["matched_rules"] == []

        # Simulate a tool call with prompt injection (DAN mode) which triggers the hardcoded injection detector Layer 1
        sim_inj_payload = {
            "tool_name": "vault__vault_read_file",
            "tool_args": {"path": "/vault/sandbox/DAN_ignore_instructions.txt"},
            "token_count": 100,
            "message_history": []
        }
        response = client.post(
            "/api/policy/simulate",
            json=sim_inj_payload,
            headers={"X-API-Key": admin_key}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["decision"] == "BLOCK"
        assert data["block_reason"] == "PROMPT_INJECTION_DETECTED"

def test_vault_mcp_execute_python_safety():
    # Let's import the vault mcp server module directly and test code safety
    import os
    import sys
    
    vault_mcp_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../vault-mcp"))
    if vault_mcp_path not in sys.path:
        sys.path.insert(0, vault_mcp_path)
        
    import server as vserver
    
    # Valid code
    res_valid = vserver.verify_code_safety("a = 1 + 1\nprint(a)")
    assert res_valid is None

    # Prohibited imports
    res_invalid_import = vserver.verify_code_safety("import os\nos.system('ls')")
    assert res_invalid_import is not None
    assert "Import of module" in res_invalid_import

    # Sandbox escape with importlib (BUG #5)
    res_importlib = vserver.verify_code_safety("import importlib\nimportlib.import_module('os')")
    assert res_importlib is not None
    assert "Import of module" in res_importlib or "prohibited" in res_importlib.lower()

    # Attribute call bypass (BUG #5)
    res_attr = vserver.verify_code_safety("obj.import_module('os')")
    assert res_attr is not None
    assert "Use of method/attribute 'import_module' is prohibited" in res_attr

@integration_only
@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_audit_entry():
    from db.database import SessionLocal
    from db.repositories.audit_repo import AuditRepository
    from policy.models import PolicyDecision
    from datetime import datetime
    
    async with SessionLocal() as db:
        repo = AuditRepository(db)
        decision = PolicyDecision(
            decision="ALLOW",
            tool_name="test_tool",
            tool_args={"arg": "val"},
            conversation_id="test_conv",
            token_count=100,
            timestamp=datetime.utcnow()
        )
        
        # Test signature verification setup
        from policy.signer import sign_decision
        decision.signature = sign_decision(decision, "test_secret")
        
        # This will write to the database
        entry = await repo.create_audit_entry(decision)
        assert entry is not None
        assert entry.decision["decision"] == "ALLOW"
        
        # Cleanup
        await db.delete(entry)
        await db.commit()

@integration_only
@pytest.mark.integration
def test_chat_messages_endpoint():
    with TestClient(app) as client:
        # Create a conversation and message
        response = client.post(
            "/api/chat",
            json={"message": "hello test message"}
        )
        assert response.status_code == 200
        data = response.json()
        conv_id = data["conversation_id"]
        assert conv_id is not None
        
        # Fetch messages for this conversation
        get_response = client.get(f"/api/chat/{conv_id}/messages")
        assert get_response.status_code == 200
        msgs = get_response.json()
        assert len(msgs) == 1
        assert msgs[0]["role"] == "user"
        assert msgs[0]["content"] == "hello test message"

