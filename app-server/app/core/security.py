import hmac

from fastapi import Header, HTTPException, status

from app.core.config import get_settings


async def require_internal_key(x_internal_key: str = Header(default="")) -> None:
    if not hmac.compare_digest(x_internal_key, get_settings().INTERNAL_API_KEY):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
