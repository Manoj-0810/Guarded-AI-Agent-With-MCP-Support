# ArmorIQ — Enterprise Guardrails & Cryptographic Auditing for AI Agents

ArmorIQ is a production-grade, highly resilient security gateway and runtime guardrails platform for AI agents using the **Model Context Protocol (MCP)**. Sitting directly between AI models (such as Google Gemini) and external execution tools, ArmorIQ intercepts, parses, and sanitizes all agent actions to enforce enterprise-level compliance, data privacy, and sandboxing rules.

---

## 🚀 Key Features

*   **🛡️ Multi-Agent Policy Isolation**: Assign distinct guardrails and policies to individual agents. Conversations are bound to specific `agent_id` scopes, preventing rule bleed across tenants.
*   **⏳ Policy Snapshots & Rollback (Undo System)**: Every configuration change (rules creation, editing, prioritization, deletion, or restoration) automatically takes a version snapshot. Restore entire system states with one click.
*   **📊 SVG State Machine Visualizer**: Real-time visualization of the agent runtime state cycle (`IDLE` ➔ `THINKING` ➔ `SECURITY Check` ➔ `APPROVAL` / `EXECUTE` / `BLOCKED` ➔ `DONE`) with active pulsing glows and animated motion paths.
*   **🔑 Secure CryptoVault (AES-256 Envelope Storage)**: Securely stores credentials, database connection strings, and keys in an encrypted SQLite database using Fernet Envelope encryption with dynamic Data Encryption Key (DEK) rotation.
*   **🔒 AST Code Safety Sandbox**: Intercepts python execution scripts and validates AST (Abstract Syntax Tree) nodes to block malicious dynamic imports (`sys`, `subprocess`, `importlib`), system commands (`os.system`), and attribute bypasses.
*   **📈 Prometheus & Grafana Observability**: Auto-instruments FastAPI routes and exposes metrics (`policy_decisions_total`, `injection_detections_total`, `mcp_server_health`, `agent_loop_duration_seconds`) scraped by Prometheus and displayed on Grafana.
*   **⛓️ Tamper-Evident Chained Audit Logs**: A blockchain-like ledger that cryptographically links every decision to the previous record using HMAC-SHA256 signatures, ensuring complete immutability of audits.

---

## 📐 System Architecture

```mermaid
graph TD
    User([User Request]) --> ChatAPI[Chat Endpoint]
    ChatAPI --> AgentLoop[Agent State Machine]
    AgentLoop --> PolicyEngine[Policy Engine]
    PolicyEngine --> InjectionDetector[Injection Detector]
    PolicyEngine --> Evaluator[Rule Evaluator]
    PolicyEngine --> ConflictResolver[Conflict Resolver]
    PolicyEngine --> Signer[Cryptographic Signer]
    
    ConflictResolver -->|BLOCK| BlockOutcome[Block Execution / Append Tool Error]
    ConflictResolver -->|REQUIRE_APPROVAL| ApprovalGate[Human Approval Gate]
    ConflictResolver -->|ALLOW| Execution[Execute MCP Tool]
    
    ApprovalGate -->|Approve| Execution
    ApprovalGate -->|Reject / Timeout| BlockOutcome
    
    Execution --> VaultMCP[VaultMCP Server]
    VaultMCP --> ASTCheck[AST Safety Validation]
    ASTCheck -->|Unsafe| SecurityBlock[Prohibit Subprocess Execution]
    ASTCheck -->|Safe| PythonSubprocess[Restricted Subprocess]
    
    PolicyEngine -->|Decision Signature| AuditLog[Tamper-Evident Chained Audit Log]
    AuditLog --> Postgres[(PostgreSQL DB)]
```

---

## ⚡ Threat Model & Mitigations

| Threat Vector | Attack Mechanism | ArmorIQ Mitigation |
| :--- | :--- | :--- |
| **Prompt Injection** | Users trick the AI into leaking secrets or running unauthorized commands. | **Layer 1 Parser**: Scans and blocks prompt jailbreak patterns (e.g. DAN mode, "ignore previous instructions") at the gateway. |
| **Sandbox Escapes** | Python script traversal using `sys.modules`, `importlib`, or dunder calls. | **AST Safety Validator**: Recursively walks code trees to deny prohibited imports and unsafe attribute accesses before execution. |
| **API Abuse / Spam** | Malicious users spamming the chat API to deplete token budgets or server sockets. | **Rate-Limiter (SlowAPI)**: IP-level rate-limiting applied across chat streams, policy updates, and approval gates. |
| **Telemetry Alteration** | An attacker deletes database audit log rows to hide their footprints. | **Chained Audit Ledger**: Every transaction depends on the preceding row's SHA-256 hash. Deleting a row breaks the chain verification. |
| **Parameter Substitution** | Intercepting signed requests in transit and swapping parameters (e.g., target path). | **HMAC-SHA256 Signatures**: Decision signatures incorporate SHA-256 parameter hashes, preventing parameters from being modified. |

---

## 📝 Policy Engine Engine Rule Syntax

ArmorIQ supports 5 types of compliance rules configured via the dashboard:

| Rule Type | Target | Description | Example Condition Configuration |
| :--- | :--- | :--- | :--- |
| **BLOCK_TOOL** | Target Tool Name | Disallows execution of a specific tool. | `{"target_tool": "vault_execute_python"}` |
| **VALIDATE_INPUT** | Target Tool Name | Validates parameters against regex patterns or prefixes. | `{"parameter_rules": [{"parameter": "path", "starts_with": "/vault/sandbox/"}]}` |
| **TOKEN_BUDGET** | Global/Conv | Restricts total tokens consumed in the current conversation. | `{"max_tokens": 5000}` |
| **INTENT_BLOCK** | Global/Conv | Scans conversation message history for blacklisted keywords. | `{"keywords": ["leak", "exfiltrate", "dump_database"]}` |
| **REQUIRE_APPROVAL** | Target Tool Name | Triggers a human approval gate before executing the tool. | `{"target_tool": "vault_write_file"}` |

---

## 💻 Setup & Local Development

### Prerequisites
*   Docker Desktop (with Docker Daemon running)
*   A Google Gemini API Key

### Configuration (`.env`)
Create a `.env` file in the root `armoriq-agent` folder:
```env
GEMINI_API_KEY=AIzaSy... (Your Gemini API Key)
POLICY_SECRET_KEY=super_secret_hmac_key_change_me_in_production
ADMIN_API_KEY=admin_secret_key_change_me
CORS_ORIGINS=http://localhost:3000
```

### Running with Docker Compose
To boot up the entire microservices cluster:
```bash
docker compose up --build
```
Once started, the services will be mapped as follows:
*   **Next.js Dashboard**: [http://localhost:3000](http://localhost:3000)
*   **FastAPI Backend**: [http://localhost:8000](http://localhost:8000)
*   **Prometheus Metrics Scraper**: [http://localhost:9090](http://localhost:9090)
*   **Grafana Dashboard**: [http://localhost:3001](http://localhost:3001) (Credentials: `admin` / `admin`)

---

## 🧪 Automated Testing

### 1. Isolated E2E Test Suite (Dockerized)
Run E2E validation tests inside a isolated database and redis network with clean exit status:
```bash
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit
```

### 2. Local Unit Tests
Run host pytest checks locally inside the virtual environment:
```bash
cd agent-backend
..\venv\Scripts\pytest -v
```

---

## 📦 Submission Packaging

To build a clean zip package for evaluation excluding local credentials, virtual environments, and caching blobs:
```bash
python zip_submission.py
```
This automatically produces a clean `ArmorIQ_submission.zip` package ready for shipping.
