from fastapi import APIRouter, Depends
from .dependencies import verify_internal_api_secret
from app.integrations.unipile.models import ViralFinderRequest
from app.services.viral_finder import analyze_viral_creator

router = APIRouter(dependencies=[Depends(verify_internal_api_secret)])

@router.post("/analyze/viral-finder")
async def analyze_viral_finder(request: ViralFinderRequest):
    """
    Full pipeline in one call: Unipile fetch → score all posts → extract hook + keywords + format for top N
    """
    return await analyze_viral_creator(
        workspace_id=request.workspace_id,
        linkedin_url=request.linkedin_url,
        limit=request.limit,
        creator_avg_rate=request.creator_avg_rate
    )

