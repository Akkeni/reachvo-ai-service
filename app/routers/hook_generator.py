import re
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from .dependencies import verify_internal_api_secret
from app.services.hook_generator import HookGeneratorService
import subprocess

router = APIRouter(dependencies=[Depends(verify_internal_api_secret)])

_LINKEDIN_PROFILE_RE = re.compile(
    r'^https?://'
    r'(?:[a-z0-9\-]+\.)?'
    r'linkedin\.com'
    r'/in/'
    r'[^/?#\s]+'
    r'/?'
    r'(?:[?#].*)?$',
    re.IGNORECASE
)

class PostInput(BaseModel):
    id: str
    post_text: str = Field(..., max_length=5000)
    outlier_score: float

class HookGeneratorRequest(BaseModel):
    workspace_id: str = Field(..., min_length=1, max_length=100)
    topic: str = Field(..., min_length=3, max_length=500)
    linkedin_url: str = Field(..., max_length=500)
    target_audience: str = Field(..., min_length=3, max_length=200)
    tone: str = Field(default="professional", max_length=50)
    posts: list[PostInput] = Field(..., min_length=1, max_length=100)
    framework: str = Field(default="general", max_length=50)

    @field_validator('linkedin_url', mode='before')
    @classmethod
    def validate_linkedin_profile_url(cls, v: str) -> str:
        if not _LINKEDIN_PROFILE_RE.match(v.strip()):
            raise ValueError('Invalid LinkedIn profile URL format')
        return v

class HookWithScore(BaseModel):
    hook: str
    engagement_prediction: float

class HookGeneratorResponse(BaseModel):
    hooks: list[HookWithScore]
    provider: str
    prompt_version: str
    cluster_lift_scores: list[float]


def get_git_commit_sha() -> str:
    try:
        sha = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL
        ).decode("ascii").strip()
        return sha
    except Exception:
        return "unknown"

@router.post("/generate/hooks", response_model=HookGeneratorResponse)
async def generate_hooks(request: HookGeneratorRequest):
    print('hooks generator service called ')

    hooks, provider, latency, error, lift_scores = await HookGeneratorService.generate_hooks_variants(
        topic=request.topic,
        linkedin_url=request.linkedin_url,
        target_audience=request.target_audience,
        tone=request.tone,
        posts=request.posts,
        framework=request.framework
    )
    if error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"LLM generation failed: {error}"
        )
        
    git_sha = get_git_commit_sha()
    return HookGeneratorResponse(
        hooks=[HookWithScore(**h) for h in hooks],
        provider=provider,
        prompt_version=f"hook_generation_v1:{git_sha}",
        cluster_lift_scores=lift_scores
    )
