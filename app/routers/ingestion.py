import os
from fastapi import APIRouter, Depends, HTTPException
from .dependencies import verify_internal_api_secret
from app.integrations.unipile.models import IngestCreatorPostsRequest, IngestCompetitorPostsRequest
from app.integrations.unipile.client import unipile_client
from app.integrations.unipile.models import UnipilePost

router = APIRouter(dependencies=[Depends(verify_internal_api_secret)])

@router.post("/ingest/creator-posts")
async def ingest_creator_posts(
    request: IngestCreatorPostsRequest
):
    """
    Fetches from Unipile (incremental since lastFetchedAt).
    Returns posts + updated avgEngagementRate.
    """
    try:
        posts = await unipile_client.fetch_creator_posts(
            linkedin_url=request.linkedin_url,
            since_date=request.since_date,
            limit=request.limit
        )
        
        # Enrich profile to get the latest engagement rate
        profile = await unipile_client.fetch_creator_profile(request.linkedin_url)
        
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

@router.post("/ingest/competitor-posts")
async def ingest_competitor_posts(
    request: IngestCompetitorPostsRequest
):
    """
    Fetches from Unipile for competitor tracking.
    Returns posts + updated avgEngagementRate.
    """
    try:
        posts = await unipile_client.fetch_creator_posts(
            linkedin_url=request.linkedin_url,
            since_date=request.since_date,
            limit=request.limit
        )
        
        # Enrich profile to get the latest engagement rate
        profile = await unipile_client.fetch_creator_profile(request.linkedin_url)
        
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

