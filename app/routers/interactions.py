from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import List
import os
from .dependencies import verify_internal_api_secret
from ..integrations.unipile.client import UnipileClient
from ..integrations.unipile.models import PostInteraction, UnipileCreatorProfile

router = APIRouter(dependencies=[Depends(verify_internal_api_secret)])

# Lazy client initialization
def get_unipile_client():
    api_key = os.environ.get("UNIPILE_API_KEY", "")
    base_url = os.environ.get("UNIPILE_API_BASE_URL", "https://api.unipile.com")
    return UnipileClient(api_key=api_key, base_url=base_url)

class FetchInteractionsRequest(BaseModel):
    platform_post_id: str = Field(..., min_length=1, max_length=100)

class EnrichCreatorRequest(BaseModel):
    linkedin_url: str = Field(..., min_length=1, max_length=500)

@router.post("/posts/interactions", response_model=List[PostInteraction])
async def fetch_post_interactions(
    request: FetchInteractionsRequest,
    client: UnipileClient = Depends(get_unipile_client)
):
    try:
        return await client.fetch_post_interactions(request.platform_post_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/creator/enrich", response_model=UnipileCreatorProfile)
async def enrich_creator(
    request: EnrichCreatorRequest,
    client: UnipileClient = Depends(get_unipile_client)
):
    try:
        return await client.fetch_creator_profile(request.linkedin_url)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
