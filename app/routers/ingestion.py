import os
from fastapi import APIRouter, Depends, HTTPException
from .dependencies import verify_internal_api_secret
from ..integrations.unipile.models import IngestCreatorPostsRequest
from ..integrations.unipile.client import UnipileClient

router = APIRouter(dependencies=[Depends(verify_internal_api_secret)])

def get_unipile_client():
    api_key = os.environ.get("UNIPILE_API_KEY", "")
    base_url = os.environ.get("UNIPILE_API_BASE_URL", "https://api.unipile.com")
    return UnipileClient(api_key=api_key, base_url=base_url)

@router.post("/ingest/creator-posts")
async def ingest_creator_posts(
    request: IngestCreatorPostsRequest,
    client: UnipileClient = Depends(get_unipile_client)
):
    """
    Fetches from Unipile (incremental since lastFetchedAt).
    Returns posts + updated avgEngagementRate.
    """
    try:
        posts = await client.fetch_creator_posts(
            linkedin_url=request.linkedin_url,
            since_date=request.since_date,
            limit=request.limit
        )
        
        # Enrich profile to get the latest engagement rate
        profile = await client.fetch_creator_profile(request.linkedin_url)
        
        is_restricted = False
        if profile.raw_metadata and profile.raw_metadata.get("restricted"):
            is_restricted = True
        
        return {
            "status": "restricted" if is_restricted else "ok",
            "posts": posts,
            "avgEngagementRate": profile.avg_engagement_rate,
            "bio": profile.bio,
            "location": profile.location,
            "rawMetadata": profile.raw_metadata,
            "headline": profile.headline,
            "avatarUrl": profile.avatar_url,
            "followersCount": profile.followers_count,
            "linkedinId": profile.raw_metadata.get("id") if profile.raw_metadata else None
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
