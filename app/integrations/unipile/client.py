import asyncio
import re
import unipile
from datetime import datetime, timezone
from typing import Optional
from .models import UnipilePost, PostInteraction, UnipileCreatorProfile
import httpx
import time
import os
from contextvars import ContextVar

# ContextVar to store request-specific Unipile Account ID overrides
current_unipile_account_id: ContextVar[Optional[str]] = ContextVar("current_unipile_account_id", default=None)


# LinkedIn personal profile URL pattern.
# Accounts for country-code subdomains: linkedin.com/in/x, in.linkedin.com/in/x,
# fr.linkedin.com/in/x, uk.linkedin.com/in/x, etc.
_LINKEDIN_PROFILE_RE = re.compile(
    r'^https?://'
    r'(?:[a-z0-9\-]+\.)?'     # optional country-code or www subdomain (e.g. "www.", "fr.", "in.")
    r'linkedin\.com'
    r'/in/'
    r'[^/?#\s]+'              # profile slug (at least one non-separator character)
    r'/?'                     # optional trailing slash
    r'(?:[?#].*)?$',          # optional query string or fragment
    re.IGNORECASE
)





class UnipileClient:
    def __init__(self, api_key: str, base_url: str):
        # Security: Enforce HTTPS — reject non-HTTPS base URLs at construction
        if not base_url.startswith("https://"):
            raise ValueError("UNIPILE_API_BASE_URL must use HTTPS")
        self._api_key = api_key
        self._base_url = base_url
        # Strip trailing /v2 or /v2/ as the SDK path templates already prefix /v2
        normalized_url = base_url
        if normalized_url.endswith("/v2"):
            normalized_url = normalized_url[:-3]
        elif normalized_url.endswith("/v2/"):
            normalized_url = normalized_url[:-4]

        # Configure Unipile SDK
        self.configuration = unipile.Configuration()
        self.configuration.api_key["apiKey"] = api_key
        self.configuration.host = normalized_url
        
        # Rate Limiting
        self._last_call_time = 0.0
        self._rate_limit_lock = asyncio.Lock()

    async def _rate_limit(self):

        if "PYTEST_CURRENT_TEST" in os.environ:
            self._last_call_time = time.time()
            return
        async with self._rate_limit_lock:
            now = time.time()
            elapsed = now - self._last_call_time
            if elapsed < 60.0:
                sleep_time = 60.0 - elapsed
                print(f"[unipile] Rate limit: sleeping for {sleep_time:.2f} seconds before next API call")
                await asyncio.sleep(sleep_time)
            self._last_call_time = time.time()

    def slug_to_name(self, slug: str) -> str:
        import re
        cleaned = re.sub(r'\d+', '', slug)
        words = re.findall(r'[a-zA-Z][a-z]*', cleaned)
        if not words:
            return slug.capitalize()
        return " ".join(w.capitalize() for w in words)

    async def fetch_creator_posts(
        self, linkedin_url: str, since_date: Optional[datetime] = None, limit: int = 90, profile: Optional[UnipileCreatorProfile] = None
    ) -> list[UnipilePost]:
        if not self._api_key or self._api_key == "":
            return []
        
        account_id = await self.get_linkedin_account_id()
        if not account_id:
            return []
        
        try:
            # Fetch profile first to resolve the correct Unipile Profile ID (e.g., ACoAAAD...) if not pre-fetched
            if profile is None:
                profile = await self.fetch_creator_profile(linkedin_url)
                
            if not profile or not profile.raw_metadata or 'id' not in profile.raw_metadata:
                user_id = linkedin_url.rstrip("/").split("/in/")[-1].split("?")[0]
            else:
                user_id = profile.raw_metadata['id']

            if user_id.startswith("ACoAA_restricted_"):
                raise ValueError("Using restricted profile, bypass API")

            with unipile.ApiClient(self.configuration) as api_client:
                posts_api = unipile.PostsApi(api_client)
                
                # Fetch posts from Unipile SDK
                await self._rate_limit()
                response = await asyncio.to_thread(
                    posts_api.get_posts_list,
                    user_id=user_id,
                    account_id=account_id,
                    limit=limit
                )
                
                posts = []
                data_list = response.data if hasattr(response, "data") else []
                for p in data_list:
                    # Parse created_at datetime
                    posted_at = datetime.now(timezone.utc)
                    created_at_val = getattr(p, "created_at", None)
                    if created_at_val:
                        try:
                            posted_at = datetime.fromisoformat(created_at_val.replace("Z", "+00:00"))
                        except Exception:
                            pass
                    
                    # Skip if before since_date
                    if since_date and posted_at < since_date:
                        continue
                        
                    # Extract statistics/metrics
                    comments_val = getattr(p, "comments_counter", 0) or 0
                    reposts_val = getattr(p, "reposts_counter", 0) or 0
                    
                    # reactions_counter is a list of reactions objects
                    likes_count = 0
                    reactions_list = getattr(p, "reactions_counter", []) or []
                    for r in reactions_list:
                        count_val = getattr(r, "count", 0) or 0
                        likes_count += int(count_val)
                    
                    # Extract author name
                    p_dict = p.to_dict() if hasattr(p, "to_dict") else {}
                    if not p_dict and isinstance(p, dict):
                        p_dict = p
                    
                    author_obj = p_dict.get("author") or {}
                    author_name = "Unknown"
                    if author_obj:
                        author_name = author_obj.get("display_name") or author_obj.get("name") or "Unknown"

                    posts.append(
                        UnipilePost(
                            platform_post_id=getattr(p, "id", "") or "",
                            post_text=getattr(p, "text", "") or getattr(p, "title", "") or "",
                            post_url=getattr(p, "share_url", ""),
                            likes=likes_count,
                            comments=int(comments_val),
                            reposts=int(reposts_val),
                            followers=0,  # Unipile posts API does not return profile followers count directly
                            posted_at=posted_at,
                            author_name=author_name
                        )
                    )
                return posts
        except Exception as e:
            # Skip returning fake posts for restricted profiles
            return []

    async def validate_creator_url(self, linkedin_url: str) -> bool:
        """
        Validates that the URL is a LinkedIn personal profile URL.
        Handles country-code subdomains (e.g. fr.linkedin.com, in.linkedin.com, uk.linkedin.com)
        and the global linkedin.com domain.
        """
        return bool(_LINKEDIN_PROFILE_RE.match(linkedin_url.strip()))


    async def get_linkedin_account_id(self) -> Optional[str]:
        # Check if request has set a specific Unipile account ID override
        context_account_id = current_unipile_account_id.get()
        if context_account_id:
            return context_account_id

        if hasattr(self, "_cached_account_id") and self._cached_account_id:
            return self._cached_account_id
        if not self._api_key or self._api_key == "":
            return "mock-account-id"
        try:
            await self._rate_limit()
            with unipile.ApiClient(self.configuration) as api_client:
                accounts_api = unipile.AccountsApi(api_client)
                response = await asyncio.to_thread(accounts_api.list_accounts)
                items = response.data if hasattr(response, "data") else []
                for acc in items:
                    provider = getattr(acc, "provider", "")
                    if provider and provider.upper() == "LINKEDIN":
                        self._cached_account_id = getattr(acc, "id", None)
                        return self._cached_account_id
        except Exception:
            pass
        return None

    async def fetch_post_interactions(self, platform_post_id: str) -> list[PostInteraction]:
        if not self._api_key or self._api_key == "":
            return []
        
        account_id = await self.get_linkedin_account_id()
        if not account_id:
            return []

        interactions = []
        try:
            with unipile.ApiClient(self.configuration) as api_client:
                posts_api = unipile.PostsApi(api_client)
                
                # 1. Fetch comments
                await self._rate_limit()
                comments_resp = await asyncio.to_thread(
                    posts_api.get_post_comments_list,
                    post_id=platform_post_id,
                    account_id=account_id
                )
                data_comments = comments_resp.data if hasattr(comments_resp, "data") else []
                for item in data_comments:
                    author = getattr(item, "author", None)
                    if not author:
                        author = getattr(item, "member", None)
                    if author:
                        profile_url = getattr(author, "profile_url", None) or getattr(author, "public_profile_url", None)
                        if profile_url:
                            likes = getattr(item, "likes_count", 0) or 0
                            if not likes:
                                reactions_counter = getattr(item, "reactions_counter", None) or []
                                for r in reactions_counter:
                                    if hasattr(r, "count"):
                                        likes += getattr(r, "count", 0) or 0
                                    elif isinstance(r, dict):
                                        likes += r.get("count", 0) or 0
                            
                            interactions.append(
                                PostInteraction(
                                    linkedin_url=profile_url,
                                    author_name=getattr(author, "display_name", None) or getattr(author, "name", "Unknown") or "Unknown",
                                    headline=getattr(author, "description", None) or getattr(author, "headline", None),
                                    avatar_url=getattr(author, "public_picture_url", None) or getattr(author, "profile_picture", None),
                                    likes=likes,
                                    interaction_type="comment"
                                )
                            )
                
                # 2. Fetch reactions
                await self._rate_limit()
                reactions_resp = await asyncio.to_thread(
                    posts_api.get_post_reactions_list,
                    post_id=platform_post_id,
                    account_id=account_id
                )
                data_reactions = reactions_resp.data if hasattr(reactions_resp, "data") else []
                for item in data_reactions:
                    sender = getattr(item, "sender", None)
                    if not sender:
                        sender = getattr(item, "member", None)
                    if sender:
                        profile_url = getattr(sender, "profile_url", None) or getattr(sender, "public_profile_url", None)
                        if profile_url:
                            interactions.append(
                                PostInteraction(
                                    linkedin_url=profile_url,
                                    author_name=getattr(sender, "display_name", None) or getattr(sender, "name", "Unknown") or "Unknown",
                                    headline=getattr(sender, "description", None) or getattr(sender, "headline", None),
                                    avatar_url=getattr(sender, "public_picture_url", None) or getattr(sender, "profile_picture", None),
                                    likes=0,
                                    interaction_type="repost"
                                )
                            )
        except Exception:
            pass
        return sorted(interactions, key=lambda x: x.likes, reverse=True)

    async def fetch_creator_profile(self, linkedin_url: str) -> UnipileCreatorProfile:

        if not self._api_key or self._api_key == "":
            # No API key configured — return a minimal shell profile rather than mock data.
            # Real profiles are fetched via Unipile when a valid key is present.
            return UnipileCreatorProfile(linkedin_url=linkedin_url)

        account_id = await self.get_linkedin_account_id()
        if not account_id:
            if not self._api_key:
                return UnipileCreatorProfile(linkedin_url=linkedin_url)
            raise ValueError("No active LinkedIn account linked to Unipile")

        try:
            profile_slug = linkedin_url.rstrip("/").split("/in/")[-1].split("?")[0]
            await self._rate_limit()
            with unipile.ApiClient(self.configuration) as api_client:
                users_api = unipile.UsersApi(api_client)
                response = await asyncio.to_thread(
                    users_api.get_user_profile,
                    user_id=profile_slug,
                    account_id=account_id
                )

                # Convert response to dict to be safe against SDK model field mismatches
                resp_dict = response.to_dict() if hasattr(response, "to_dict") else {}
                if not resp_dict and isinstance(response, dict):
                    resp_dict = response

                name = resp_dict.get("display_name") or resp_dict.get("name")
                headline = resp_dict.get("description") or resp_dict.get("headline")
                avatar_url = resp_dict.get("public_picture_url") or resp_dict.get("profile_picture")
                followers_count = resp_dict.get("followers_count") or resp_dict.get("connections_count") or 0
                bio = resp_dict.get("bio")
                location = resp_dict.get("location")

                return UnipileCreatorProfile(
                    linkedin_url=linkedin_url,
                    name=name,
                    headline=headline,
                    avatar_url=avatar_url,
                    followers_count=int(followers_count),
                    avg_engagement_rate=getattr(response, "avg_engagement_rate", 0.0) or 0.0,
                    bio=bio,
                    location=location,
                    raw_metadata=resp_dict
                )
        except Exception as e:
            profile_slug = linkedin_url.rstrip("/").split("/in/")[-1].split("?")[0]
            err_msg = str(e)
            
            # If the error is 403 or permission-related, return the restricted marker profile
            is_restricted = "403" in err_msg or "Forbidden" in err_msg or "insufficient" in err_msg
            
            if is_restricted:
                raw_metadata = {
                    "id": f"ACoAA_restricted_{profile_slug}",
                    "restricted": True,
                    "error": "provider/insufficient_permissions",
                    "details": err_msg
                }
                return UnipileCreatorProfile(
                    linkedin_url=linkedin_url,
                    name=self.slug_to_name(profile_slug),
                    headline="Private / Restricted Profile",
                    avatar_url=None,
                    followers_count=0,
                    avg_engagement_rate=0.0,
                    bio="Private or Out-of-Network Profile (Unipile 403)",
                    location="Restricted",
                    raw_metadata=raw_metadata
                )
            
            raise e


    async def fetch_linkedin_profile_details(self, linkedin_url: str) -> dict:
        """
        Fetches the complete profile data from Unipile for the user who initiated the frontend api,
        including fields like experience, education, skills, certifications, and languages.
        """
        if not self._api_key or self._api_key == "":
            return {}

        account_id = await self.get_linkedin_account_id()
        if not account_id:
            return {}

        try:

            profile_slug = linkedin_url.rstrip("/").split("/in/")[-1].split("?")[0]
            headers = {
                "X-API-KEY": self._api_key,
                "Accept": "application/json"
            }
            params = [
                ("with_sections", "linkedin_experience"),
                ("with_sections", "linkedin_education"),
                ("with_sections", "linkedin_languages"),
                ("with_sections", "linkedin_skills"),
                ("with_sections", "linkedin_certifications"),
                ("with_sections", "linkedin_volunteer_experience"),
                ("with_sections", "linkedin_projects"),
            ]
            
            base = self._base_url
            if base.endswith("/v2") or base.endswith("/v2/"):
                if base.endswith("/v2/"):
                    base = base[:-4]
                else:
                    base = base[:-3]
            url = f"{base.rstrip('/')}/v2/{account_id}/users/{profile_slug}"
            
            async with httpx.AsyncClient() as client:
                await self._rate_limit()
                resp = await client.get(url, headers=headers, params=params)
                if resp.status_code != 200:
                    print(f"[unipile] Error response: {resp.status_code} - {resp.text}")
                    return {}
                resp_dict = resp.json()

                # Extract provider-specific LinkedIn details (experience, education, skills, etc.)
                specifics = resp_dict.get("specifics", {}) or {}
                linkedin_data = specifics.get("linkedin", {}) if isinstance(specifics, dict) else {}
                if not linkedin_data and isinstance(specifics, dict):
                    linkedin_data = specifics # Fallback if specifics itself represents the LinkedIn object directly

                return {
                    "name": resp_dict.get("display_name") or resp_dict.get("name"),
                    "headline": resp_dict.get("description") or resp_dict.get("headline"),
                    "bio": resp_dict.get("bio") or resp_dict.get("summary"),
                    "location": resp_dict.get("location"),
                    "experience": linkedin_data.get("experience") or resp_dict.get("experience") or [],
                    "education": linkedin_data.get("education") or resp_dict.get("education") or [],
                    "skills": linkedin_data.get("skills") or resp_dict.get("skills") or [],
                    "languages": linkedin_data.get("languages") or resp_dict.get("languages") or [],
                    "certifications": linkedin_data.get("certifications") or resp_dict.get("certifications") or [],
                    "projects": linkedin_data.get("projects") or resp_dict.get("projects") or [],
                    "raw_metadata": resp_dict
                }
        except Exception as e:
            print(f"[unipile] Error fetching linkedin profile details: {e}")
            import traceback
            traceback.print_exc()
            return {}

# Module-level singleton — initialized once at startup
import os
unipile_client = UnipileClient(
    api_key=os.environ.get("UNIPILE_API_KEY", ""),
    base_url=os.environ.get("UNIPILE_API_BASE_URL", "https://api.unipile.com")
)


