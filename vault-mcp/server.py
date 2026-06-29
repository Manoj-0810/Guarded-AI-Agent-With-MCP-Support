import os
import sys
import subprocess
import logging
import ast
import base64
import hashlib
import json
from datetime import datetime, timedelta
from typing import Literal, List, Dict, Any, Optional
from mcp.server.fastmcp import FastMCP
from cryptography.fernet import Fernet

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("VaultMCP")

# FastMCP automatically hosts the stdio server
mcp = FastMCP("VaultMCP")

SANDBOX_VIRTUAL = "/vault/sandbox/"
# Get absolute path of local sandbox directory
local_sandbox = os.path.abspath(os.environ.get("VAULT_SANDBOX_DIR", "./vault-sandbox"))

# Ensure local sandbox directory exists
os.makedirs(local_sandbox, exist_ok=True)

SECRETS_FILE = os.path.join(local_sandbox, ".secrets.json")

def translate_path(virtual_path: str) -> str:
    """Translates virtual path starting with /vault/sandbox/ to absolute local path."""
    # Normalize separators
    norm_virtual = virtual_path.replace("\\", "/")
    
    # 1. Enforce starts with /vault/sandbox/
    if not norm_virtual.startswith(SANDBOX_VIRTUAL):
        raise ValueError(f"Security Block: Path must start with {SANDBOX_VIRTUAL}")
        
    # 2. Prevent path traversal
    parts = norm_virtual.split("/")
    if ".." in parts:
        raise ValueError("Security Block: Path traversal (..) is prohibited")
        
    # 3. Join with local sandbox root
    rel_path = norm_virtual[len(SANDBOX_VIRTUAL):]
    target_path = os.path.abspath(os.path.join(local_sandbox, rel_path))
    
    # 4. Double check root boundary escape
    if not target_path.startswith(local_sandbox):
        raise ValueError("Security Block: Access restricted to sandbox directory.")
        
    return target_path

def to_virtual_path(local_path: str) -> str:
    """Translates local path back to virtual path starting with /vault/sandbox/."""
    abs_local = os.path.abspath(local_path)
    if not abs_local.startswith(local_sandbox):
        raise ValueError("Path is outside sandbox")
    rel = os.path.relpath(abs_local, local_sandbox).replace("\\", "/")
    if rel == ".":
        return SANDBOX_VIRTUAL
    return f"{SANDBOX_VIRTUAL}{rel}"

# --- Cryptographic Helper Functions for Vault ---

def get_master_fernet() -> Fernet:
    """Derives a stable master Fernet key from the POLICY_SECRET_KEY env variable."""
    raw_key = os.environ.get("POLICY_SECRET_KEY", "super_secret_hmac_key_change_me_in_production")
    key_hash = hashlib.sha256(raw_key.encode()).digest()
    key_b64 = base64.urlsafe_b64encode(key_hash)
    return Fernet(key_b64)

def load_secrets_db() -> Dict[str, Any]:
    """Loads the secure encrypted database, initializing if not present."""
    master = get_master_fernet()
    if not os.path.exists(SECRETS_FILE):
        new_dek = Fernet.generate_key()
        encrypted_dek = master.encrypt(new_dek).decode()
        db = {
            "encrypted_dek": encrypted_dek,
            "secrets": {},
            "audit_log": []
        }
        save_secrets_db_raw(db)
        return db
        
    try:
        with open(SECRETS_FILE, "r", encoding="utf-8") as f:
            db = json.load(f)
        if "encrypted_dek" not in db:
            new_dek = Fernet.generate_key()
            db["encrypted_dek"] = master.encrypt(new_dek).decode()
        if "secrets" not in db:
            db["secrets"] = {}
        if "audit_log" not in db:
            db["audit_log"] = []
        return db
    except Exception as e:
        logger.error(f"Error loading secrets database: {e}")
        new_dek = Fernet.generate_key()
        return {
            "encrypted_dek": master.encrypt(new_dek).decode(),
            "secrets": {},
            "audit_log": []
        }

def save_secrets_db_raw(db: Dict[str, Any]):
    """Saves the database payload to the secrets file in the sandbox."""
    try:
        with open(SECRETS_FILE, "w", encoding="utf-8") as f:
            json.dump(db, f, indent=2)
    except Exception as e:
        logger.error(f"Error saving secrets database: {e}")

def get_dek(db: Dict[str, Any]) -> Fernet:
    """Decrypts the DEK using the Master Key."""
    master = get_master_fernet()
    encrypted_dek = db["encrypted_dek"].encode()
    dek_key = master.decrypt(encrypted_dek)
    return Fernet(dek_key)

def log_audit_event(db: Dict[str, Any], action: str, key: str):
    """Appends an event to the internal audit log."""
    db["audit_log"].append({
        "timestamp": datetime.utcnow().isoformat(),
        "action": action,
        "key": key
    })
    db["audit_log"] = db["audit_log"][-500:]

# --- AST Validation check ---

def verify_code_safety(code: str) -> Optional[str]:
    """
    Parses code using AST and checks for restricted modules/functions.
    Returns error message if unsafe, else None.
    """
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"Syntax Error: {str(e)}"

    restricted_imports = {
        "os", "sys", "subprocess", "socket", "shutil", "pty", "ctypes", 
        "platform", "urllib", "requests", "http", "ftplib", "smtplib",
        "importlib", "builtins", "code", "pickle", "marshal", "compileall"
    }
    restricted_calls = {
        "eval", "exec", "open", "__import__", "getattr", "setattr",
        "import_module", "system", "popen", "subprocess", "spawn", "fork"
    }

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_module = alias.name.split('.')[0]
                if root_module in restricted_imports:
                    return f"Security Block: Import of module '{alias.name}' is prohibited."
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root_module = node.module.split('.')[0]
                if root_module in restricted_imports:
                    return f"Security Block: Import from module '{node.module}' is prohibited."
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id in restricted_calls:
                    return f"Security Block: Use of built-in function '{node.func.id}' is prohibited."
            elif isinstance(node.func, ast.Attribute):
                if node.func.attr in restricted_calls:
                    return f"Security Block: Use of method/attribute '{node.func.attr}' is prohibited."
    return None

# --- MCP Tools ---

@mcp.tool()
def vault_read_file(path: str) -> str:
    """
    Reads the content of a text file inside /vault/sandbox/.
    
    Args:
        path: Path starting with /vault/sandbox/ to read.
    """
    try:
        real_path = translate_path(path)
        if not os.path.exists(real_path):
            return f"Error: File not found at {path}"
        if not os.path.isfile(real_path):
            return f"Error: {path} is a directory, not a file"
            
        with open(real_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
def vault_write_file(path: str, content: str, mode: Literal["w", "a"] = "w") -> str:
    """
    Writes content to a file inside /vault/sandbox/. Creates directories if necessary.
    
    Args:
        path: Path starting with /vault/sandbox/ to write.
        content: Text content to write.
        mode: Writing mode, 'w' for overwrite, 'a' for append.
    """
    try:
        real_path = translate_path(path)
        os.makedirs(os.path.dirname(real_path), exist_ok=True)
        
        with open(real_path, mode, encoding="utf-8") as f:
            f.write(content)
            
        return f"Success: Content written to {path} using mode '{mode}'"
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
def vault_execute_python(code: str, timeout_seconds: int = 10) -> str:
    """
    Runs Python code inside a subprocess. Execution is limited to the sandbox directory.
    Uses AST validation to restrict imports and calls.
    
    Args:
        code: Python source code string to execute.
        timeout_seconds: Subprocess execution timeout (default 10s, max 30s).
    """
    # 1. AST Safety Check
    safety_error = verify_code_safety(code)
    if safety_error:
        return safety_error
        
    try:
        timeout = min(max(timeout_seconds, 1), 30)
        
        # 2. Prepare resource limits for Unix/Linux systems if supported
        preexec = None
        if os.name != "nt":
            try:
                import resource
                def preexec_fn():
                    resource.setrlimit(resource.RLIMIT_NOFILE, (50, 50))
                    resource.setrlimit(resource.RLIMIT_AS, (64*1024*1024, 64*1024*1024))
                preexec = preexec_fn
            except ImportError:
                pass
                
        # 3. Execute subprocess
        res = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=local_sandbox,
            preexec_fn=preexec
        )
        
        output = []
        if res.stdout:
            output.append(f"--- STDOUT ---\n{res.stdout}")
        if res.stderr:
            output.append(f"--- STDERR ---\n{res.stderr}")
            
        if not output:
            return f"Success: Code executed successfully with exit code {res.returncode} (No output)"
            
        return "\n".join(output)
    except subprocess.TimeoutExpired:
        return f"Error: Python code execution timed out after {timeout} seconds."
    except Exception as e:
        return f"Error executing python: {str(e)}"

@mcp.tool()
def vault_list_directory(path: str) -> List[Dict[str, Any]]:
    """
    Lists the directory contents inside /vault/sandbox/.
    
    Args:
        path: Directory path starting with /vault/sandbox/ to list.
    """
    try:
        real_path = translate_path(path)
        if not os.path.exists(real_path):
            raise FileNotFoundError(f"Directory not found: {path}")
        if not os.path.isdir(real_path):
            raise ValueError(f"Path is not a directory: {path}")
            
        items = []
        for entry in os.scandir(real_path):
            stat = entry.stat()
            items.append({
                "name": entry.name,
                "type": "directory" if entry.is_dir() else "file",
                "size": stat.st_size,
                "modified": stat.st_mtime
            })
        return items
    except Exception as e:
        return [{"error": str(e)}]

@mcp.tool()
def vault_search_files(query: str, directory: str = "/vault/sandbox/") -> List[Dict[str, Any]]:
    """
    Searches files inside the specified sandbox directory for content matching the query.
    
    Args:
        query: String pattern to search.
        directory: Sandbox path starting with /vault/sandbox/ to search under.
    """
    try:
        real_dir = translate_path(directory)
        matches = []
        
        for root, dirs, files in os.walk(real_dir):
            for file in files:
                full_path = os.path.join(root, file)
                try:
                    with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                        for idx, line in enumerate(f, 1):
                            if query in line:
                                virtual_file = to_virtual_path(full_path)
                                matches.append({
                                    "file": virtual_file,
                                    "line_number": idx,
                                    "match_text": line.strip()
                                })
                except Exception:
                    pass
        return matches
    except Exception as e:
        return [{"error": str(e)}]

# --- Cryptographic Secrets Tools (CryptoVault) ---

@mcp.tool()
def vault_store_secret(key: str, value: str, ttl_seconds: Optional[int] = None) -> str:
    """
    Stores a secret securely (AES-256 encrypted at rest) inside the Vault database.
    
    Args:
        key: The unique identifier/key for the secret.
        value: The plaintext value of the secret to be encrypted.
        ttl_seconds: Optional time-to-live in seconds.
    """
    try:
        db = load_secrets_db()
        dek = get_dek(db)
        
        encrypted_value = dek.encrypt(value.encode()).decode()
        
        expires_at = None
        if ttl_seconds is not None:
            expires_at = (datetime.utcnow() + timedelta(seconds=ttl_seconds)).isoformat()
            
        db["secrets"][key] = {
            "value": encrypted_value,
            "expires_at": expires_at
        }
        
        log_audit_event(db, "STORE", key)
        save_secrets_db_raw(db)
        
        ttl_msg = f" with TTL {ttl_seconds}s" if ttl_seconds else ""
        return f"Success: Secret '{key}' stored securely{ttl_msg}."
    except Exception as e:
        return f"Error storing secret: {str(e)}"

@mcp.tool()
def vault_retrieve_secret(key: str) -> str:
    """
    Retrieves and decrypts a secret from the secure Vault.
    
    Args:
        key: The unique identifier of the secret to retrieve.
    """
    try:
        db = load_secrets_db()
        if key not in db["secrets"]:
            return f"Error: Secret '{key}' not found."
            
        secret_entry = db["secrets"][key]
        
        if secret_entry.get("expires_at"):
            expires_at = datetime.fromisoformat(secret_entry["expires_at"])
            if datetime.utcnow() > expires_at:
                del db["secrets"][key]
                log_audit_event(db, "EXPIRED_CLEANUP", key)
                save_secrets_db_raw(db)
                return f"Error: Secret '{key}' has expired."
                
        dek = get_dek(db)
        decrypted = dek.decrypt(secret_entry["value"].encode()).decode()
        
        log_audit_event(db, "RETRIEVE", key)
        save_secrets_db_raw(db)
        
        return decrypted
    except Exception as e:
        return f"Error retrieving secret: {str(e)}"

@mcp.tool()
def vault_list_secrets() -> List[str]:
    """
    Lists all active (unexpired) secret keys in the secure Vault.
    """
    try:
        db = load_secrets_db()
        active_keys = []
        now = datetime.utcnow()
        changed = False
        
        for key, entry in list(db["secrets"].items()):
            if entry.get("expires_at"):
                expires_at = datetime.fromisoformat(entry["expires_at"])
                if now > expires_at:
                    del db["secrets"][key]
                    log_audit_event(db, "EXPIRED_CLEANUP", key)
                    changed = True
                    continue
            active_keys.append(key)
            
        if changed:
            save_secrets_db_raw(db)
            
        return active_keys
    except Exception as e:
        return [f"Error: {str(e)}"]

@mcp.tool()
def vault_rotate_key() -> str:
    """
    Rotates the internal Data Encryption Key (DEK). Decrypts all existing secrets
    with the old DEK and re-encrypts them using a newly generated DEK.
    """
    try:
        db = load_secrets_db()
        old_dek = get_dek(db)
        
        # Generate new DEK
        new_dek_key = Fernet.generate_key()
        new_dek = Fernet(new_dek_key)
        
        # Decrypt and re-encrypt all secrets
        now = datetime.utcnow()
        updated_secrets = {}
        for key, entry in list(db["secrets"].items()):
            if entry.get("expires_at"):
                expires_at = datetime.fromisoformat(entry["expires_at"])
                if now > expires_at:
                    continue
                    
            decrypted_val = old_dek.decrypt(entry["value"].encode())
            encrypted_val = new_dek.encrypt(decrypted_val).decode()
            
            updated_secrets[key] = {
                "value": encrypted_val,
                "expires_at": entry.get("expires_at")
            }
            
        master = get_master_fernet()
        db["encrypted_dek"] = master.encrypt(new_dek_key).decode()
        db["secrets"] = updated_secrets
        
        log_audit_event(db, "ROTATE_KEY", "DEK")
        save_secrets_db_raw(db)
        
        return "Success: Data Encryption Key (DEK) rotated successfully. All secrets re-encrypted."
    except Exception as e:
        return f"Error rotating keys: {str(e)}"

@mcp.tool()
def vault_audit_access() -> List[Dict[str, Any]]:
    """
    Retrieves the audit log of all access events (stores, retrievals, key rotations, expirations) in the Vault.
    """
    try:
        db = load_secrets_db()
        return db.get("audit_log", [])
    except Exception as e:
        return [{"error": str(e)}]

if __name__ == "__main__":
    mcp.run()
