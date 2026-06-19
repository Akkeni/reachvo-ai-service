from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class UnipilePost(BaseModel):
    platform_post_id: str
    post_text: str = Field(..., max_length=5000)  # Output validation
    post_url: Optional[str]
    likes: int = Field(ge=0)
    comments: int = Field(ge=0)
    reposts: int = Field(ge=0)
    followers: int = Field(ge=0)
    posted_at: datetime
    author_name: str  # Display only — never passed to NLP models

class IngestCreatorPostsRequest(BaseModel):
    workspace_id: str = Field(..., min_length=1, max_length=100)
    creator_id: str = Field(..., min_length=1, max_length=100)
    linkedin_url: str = Field(..., max_length=500)
    since_date: Optional[datetime] = None
    limit: int = Field(default=20, ge=1, le=90)  # Capped at 90

class IngestCompetitorPostsRequest(BaseModel):
    workspace_id: str = Field(..., min_length=1, max_length=100)
    competitor_id: str = Field(..., min_length=1, max_length=100)
    linkedin_url: str = Field(..., max_length=500)
    since_date: Optional[datetime] = None
    limit: int = Field(default=20, ge=1, le=90)


class ViralFinderRequest(BaseModel):
    workspace_id: str = Field(..., min_length=1, max_length=100)
    linkedin_url: str = Field(..., max_length=500)
    limit: int = Field(default=10, ge=1, le=50)
    creator_avg_rate: Optional[float] = None

class PostInteraction(BaseModel):
    linkedin_url: str
    author_name: str
    headline: Optional[str] = None
    avatar_url: Optional[str] = None
    likes: int = 0
    interaction_type: str  # "comment" | "repost"

class UnipileCreatorProfile(BaseModel):
    linkedin_url: str
    name: Optional[str] = None
    headline: Optional[str] = None
    avatar_url: Optional[str] = None
    followers_count: int = 0
    avg_engagement_rate: float = 0.0
    bio: Optional[str] = None
    location: Optional[str] = None
    raw_metadata: Optional[dict] = None

