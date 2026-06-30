from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from .dependencies import verify_internal_api_secret
from app.services.llm.gateway import llm_gateway
import json

router = APIRouter(dependencies=[Depends(verify_internal_api_secret)])

class SentimentRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)

class SentimentResponse(BaseModel):
    sentiment: str = Field(..., description="positive | neutral | negative")
    score: float = Field(..., description="Sentiment score between 0.0 and 1.0")

@router.post("/sentiment", response_model=SentimentResponse)
async def analyze_sentiment(request: SentimentRequest):
    system_prompt = (
        "You are an AI specialized in analyzing reply sentiment of email and LinkedIn messages. "
        "Your task is to analyze the text and output a JSON object with: "
        "- 'sentiment': one of 'positive', 'neutral', or 'negative' "
        "- 'score': a confidence score between 0.0 and 1.0."
    )
    user_prompt = f"Analyze the sentiment of this outreach reply:\n\n{request.text}"
    
    try:
        raw_response = await llm_gateway.complete(system_prompt, user_prompt)
        parsed = json.loads(raw_response)
        
        sentiment = parsed.get("sentiment", "neutral").lower()
        if sentiment not in ["positive", "neutral", "negative"]:
            sentiment = "neutral"
            
        score = float(parsed.get("score", 0.5))
        
        return SentimentResponse(sentiment=sentiment, score=score)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Sentiment analysis failed: {str(e)}"
        )
