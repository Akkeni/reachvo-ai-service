from fastapi import APIRouter, Depends
from pydantic import BaseModel
from .dependencies import verify_internal_api_secret
from ..services.scoring import score_posts, PostMetrics, ScoredPost

router = APIRouter(dependencies=[Depends(verify_internal_api_secret)])

class ScorePostsRequest(BaseModel):
    posts: list[PostMetrics]
    creator_avg_rate: float

@router.post("/score/posts", response_model=list[ScoredPost])
async def score_posts_endpoint(request: ScorePostsRequest):
    """Batch scores a list of posts using canonical scoring."""
    scored = score_posts(request.posts, request.creator_avg_rate)
    return scored
