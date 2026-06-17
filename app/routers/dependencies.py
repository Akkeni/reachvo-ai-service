from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import os

security = HTTPBearer()

async def verify_internal_api_secret(credentials: HTTPAuthorizationCredentials = Depends(security)):
    expected_secret = os.environ.get("INTERNAL_API_SECRET", "")
    if not expected_secret:
        raise HTTPException(status_code=500, detail="INTERNAL_API_SECRET not configured")
    
    if credentials.credentials != expected_secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid internal API secret",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return True
