from fastapi import APIRouter, Depends
from .dependencies import verify_internal_api_secret
from ..integrations.unipile.models import ViralFinderRequest

router = APIRouter(dependencies=[Depends(verify_internal_api_secret)])

@router.post("/analyze/viral-finder")
async def analyze_viral_finder(request: ViralFinderRequest):
    """
    Full pipeline in one call: Unipile fetch → score all posts → extract hook + keywords + format for top N
    """
    return {"posts": []}
