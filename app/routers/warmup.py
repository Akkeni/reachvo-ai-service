from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from .dependencies import verify_internal_api_secret
from app.services.warmup import WarmupService

router = APIRouter(dependencies=[Depends(verify_internal_api_secret)])

class WarmupStarterResponse(BaseModel):
    subject: str = Field(..., description="Organic email subject line")
    body: str = Field(..., description="Organic email body")

class WarmupReplyRequest(BaseModel):
    subject: str = Field(..., min_length=1, description="Original subject line")
    body: str = Field(..., min_length=1, description="Original email body")

class WarmupReplyResponse(BaseModel):
    reply_body: str = Field(..., description="Organic reply email body")

@router.post("/warmup/generate-starter", response_model=WarmupStarterResponse)
async def generate_starter():
    """
    Generates highly natural organic email starter content.
    """
    res = await WarmupService.generate_starter()
    return WarmupStarterResponse(subject=res["subject"], body=res["body"])

@router.post("/warmup/generate-reply", response_model=WarmupReplyResponse)
async def generate_reply(request: WarmupReplyRequest):
    """
    Generates a realistic context-aware reply to an existing warmup thread.
    """
    res = await WarmupService.generate_reply(request.subject, request.body)
    return WarmupReplyResponse(reply_body=res["reply_body"])
