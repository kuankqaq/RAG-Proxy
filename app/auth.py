from __future__ import annotations

from fastapi import Depends, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_config

_bearer = HTTPBearer(auto_error=False)


async def verify_api_key(
    creds: HTTPAuthorizationCredentials | None = Security(_bearer),
) -> str:
    cfg = get_config()
    if not cfg.server.api_keys:
        return "anonymous"
    if creds is None:
        raise HTTPException(status_code=401, detail="Missing Authorization header")
    token = creds.credentials
    if token not in cfg.server.api_keys:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return token
