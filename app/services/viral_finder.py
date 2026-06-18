import time
import json
import re
from pathlib import Path
from typing import Optional, List, Dict, Any
from fastapi import HTTPException

from app.integrations.unipile.client import unipile_client
from app.integrations.unipile.models import UnipilePost
from app.services.llm.gateway import llm_gateway
from app.services.nlp.sanitizer import scrub_pii
from app.services.scoring import compute_engagement_score, compute_engagement_rate, compute_outlier_score

VALID_FORMAT_TYPES = {
    "listicle", "storytelling", "personal-anecdote", "contrarian",
    "problem-solution", "data-driven", "question", "other"
}

def sanitize_for_ai(text: str) -> str:
    """
    Strips potential PII (emails, phone numbers, and URLs)
    before sending text to LLMs to preserve privacy.
    """
    return scrub_pii(text)

def validate_llm_output(data: Dict[str, Any]) -> bool:
    """
    Validates the LLM response structure.
    - hook: str (<= 280 chars)
    - format_type: str (must be in VALID_FORMAT_TYPES)
    - key_takeaways: list of strings (2-4 items, each <= 100 chars)
    """
    hook = data.get("hook")
    format_type = data.get("format_type")
    key_takeaways = data.get("key_takeaways")

    if not isinstance(hook, str):
        return False
    
    # Auto-truncate hook if it exceeds 280 characters to prevent validation failures
    if len(hook) > 280:
        data["hook"] = hook[:277] + "..."
        hook = data["hook"]

    if not isinstance(format_type, str) or format_type not in VALID_FORMAT_TYPES:
        return False
    if not isinstance(key_takeaways, list):
        return False
    if not (2 <= len(key_takeaways) <= 4):
        return False
    for item in key_takeaways:
        if not isinstance(item, str) or len(item) > 100:
            return False
    return True

async def analyze_viral_creator(
    workspace_id: str,
    linkedin_url: str,
    limit: int = 50,
    creator_avg_rate: Optional[float] = None
) -> Dict[str, Any]:
    """
    Orchestrates:
    1. Validating the LinkedIn profile URL.
    2. Fetching profile info to resolve follower count.
    3. Fetching recent posts (up to limit, max 50).
    4. Scoring posts to determine outlier status.
    5. Submitting top posts to LLM for viral feature extraction.
    6. Sanitizing profile PII from prompts.
    7. Validating LLM outputs and returning final analysis.
    """
    start_time = time.time()
    
    # 1. Validate URL
    is_valid_url = await unipile_client.validate_creator_url(linkedin_url)
    if not is_valid_url:
        raise HTTPException(status_code=400, detail="Invalid LinkedIn profile URL")

    # 2. Fetch Creator Profile
    profile = await unipile_client.fetch_creator_profile(linkedin_url)
    followers_count = getattr(profile, "followers_count", 0) or 0

    # 3. Fetch Posts (limit capped at 50)
    fetch_limit = min(limit, 50)
    posts: List[UnipilePost] = await unipile_client.fetch_creator_posts(linkedin_url, limit=fetch_limit, profile=profile)

    if not posts:
        # Return empty list gracefully if no posts found
        return {
            "posts": [],
            "creator_avg_rate": creator_avg_rate or 0.0,
            "llm_meta": {
                "provider": llm_gateway.provider.value,
                "latency_ms": 0.0,
                "prompt_version": "viral_analysis_v1",
                "status": "success"
            }
        }

    # 4. Score Posts & 5. Determine creator_avg_rate
    rates = []
    scored_posts_initial = []

    for post in posts:
        # Override followers count with profile followers count (since posts api returns 0)
        post.followers = max(followers_count, 1)
        
        eng_score = compute_engagement_score(post.likes, post.comments, post.reposts)
        eng_rate = compute_engagement_rate(eng_score, post.followers)
        rates.append(eng_rate)
        
        scored_posts_initial.append({
            "post": post,
            "engagement_score": eng_score,
            "engagement_rate": eng_rate
        })

    if creator_avg_rate is None:
        creator_avg_rate = sum(rates) / len(rates) if rates else 0.0001
        if creator_avg_rate <= 0:
            creator_avg_rate = 0.0001

    # 6. Compute Outlier Scores & sort
    scored_posts = []
    for sp in scored_posts_initial:
        outlier_score = compute_outlier_score(sp["engagement_rate"], creator_avg_rate)
        scored_posts.append({
            "platform_post_id": sp["post"].platform_post_id,
            "post_text": sp["post"].post_text,
            "post_url": sp["post"].post_url,
            "likes": sp["post"].likes,
            "comments": sp["post"].comments,
            "reposts": sp["post"].reposts,
            "followers": sp["post"].followers,
            "posted_at": sp["post"].posted_at.isoformat(),
            "engagement_score": sp["engagement_score"],
            "engagement_rate": sp["engagement_rate"],
            "outlier_score": outlier_score,
            "is_viral": outlier_score >= 5.0
        })

    # Sort scored posts by outlier score descending
    scored_posts.sort(key=lambda x: x["outlier_score"], reverse=True)

    # 7. Identify top posts (always analyze the top 5 performing posts)
    top_posts = scored_posts[:5]

    # 8. LLM Analysis for each top post
    prompt_path = Path(__file__).parent.parent / "prompts" / "viral_analysis" / "v1.md"
    if not prompt_path.exists():
        raise HTTPException(status_code=500, detail="Prompt template not found")
        
    template = prompt_path.read_text()
    
    try:
        parts = template.split("System:\n")[1].split("User:\n")
        system_prompt = parts[0].strip()
        user_prompt_template = parts[1].strip()
    except IndexError:
        system_prompt = "You are an expert LinkedIn growth consultant and viral post analyst."
        user_prompt_template = template

    llm_latency_sum = 0.0
    llm_status = "success"

    # Map platform_post_id to their LLM analysis
    analysis_map = {}

    for post in top_posts:
        post_text_sanitized = sanitize_for_ai(post["post_text"])
        
        # Format user prompt
        user_prompt = user_prompt_template.format(post_text=post_text_sanitized)
        
        llm_start = time.time()
        try:
            response_text = await llm_gateway.complete(system_prompt, user_prompt)
            llm_latency_sum += (time.time() - llm_start) * 1000
            
            # Parse response JSON
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                 data = json.loads(json_match.group(0))
            else:
                 data = json.loads(response_text)

            # Validate LLM output structure
            if validate_llm_output(data):
                analysis_map[post["platform_post_id"]] = {
                    "hook": data["hook"],
                    "format_type": data["format_type"],
                    "key_takeaways": data["key_takeaways"]
                }
            else:
                # Malformed schema fallback / exclusion
                llm_status = "partial_failure"
                print(f"[viral_finder] Output validation failed for post {post['platform_post_id']}: {data}")
        except Exception as e:
            llm_status = "partial_failure"
            print(f"[viral_finder] LLM completion failed for post {post['platform_post_id']}: {e}")

    # Attach analysis back to the posts
    for post in scored_posts:
        pid = post["platform_post_id"]
        if pid in analysis_map:
            post["analysis"] = analysis_map[pid]
        else:
            post["analysis"] = None

    latency_ms = (time.time() - start_time) * 1000

    return {
        "posts": scored_posts[:5],
        "creator_avg_rate": creator_avg_rate,
        "llm_meta": {
            "provider": llm_gateway.provider.value,
            "latency_ms": llm_latency_sum,
            "prompt_version": "viral_analysis_v1",
            "status": llm_status
        }
    }
