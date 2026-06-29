import os
import hmac
from fastapi import Header, HTTPException, status

async def require_admin_key(x_api_key: str = Header(None, alias="X-API-Key")):
    expected = os.getenv("ADMIN_API_KEY", "admin_secret_key_change_me")
    if not x_api_key or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key"
        )
