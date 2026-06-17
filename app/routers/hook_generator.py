import time
import json
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from .dependencies import verify_internal_api_secret
from ..services.llm.gateway import llm_gateway

router = APIRouter(dependencies=[Depends(verify_internal_api_secret)])

class HookGeneratorRequest(BaseModel):
    workspace_id: str = Field(..., min_length=1, max_length=100)
    topic: str = Field(..., min_length=3, max_length=500)
    persona: str = Field(..., max_length=200)  # e.g. "B2B founder, SaaS"
    viral_post_ids: list[str] = Field(..., min_length=1, max_length=10)
    viral_hooks: list[str] = Field(..., min_length=1, max_length=10)

class HookGeneratorResponse(BaseModel):
    hooks: list[str]
    provider: str
    prompt_version: str

@router.post("/generate/hooks", response_model=HookGeneratorResponse)
async def generate_hooks(request: HookGeneratorRequest):
    from app.services.hook_generator import HookGeneratorService
    
    hooks, provider, latency, error = await HookGeneratorService.generate_hooks_variants(
        topic=request.topic,
        persona=request.persona,
        viral_hooks=request.viral_hooks
    )
    
    if error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"LLM generation failed: {error}"
        )
        
    return HookGeneratorResponse(
        hooks=hooks,
        provider=provider,
        prompt_version="hook_generation_v1"
    )
