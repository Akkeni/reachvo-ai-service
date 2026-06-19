import pytest
from unittest.mock import patch, AsyncMock
from fastapi import HTTPException
from app.services.viral_finder import validate_llm_output, analyze_viral_creator
from app.integrations.unipile.models import UnipilePost, UnipileCreatorProfile

def test_validate_llm_output_valid():
    valid_payload = {
        "hook": "This is a great hook that is under 280 chars.",
        "format_type": "contrarian",
        "key_takeaways": [
            "Takeaway one is concise.",
            "Takeaway two is also concise and short."
        ]
    }
    assert validate_llm_output(valid_payload) is True

def test_validate_llm_output_invalid_hook():
    invalid_payload = {
        "hook": "a" * 300, # over 280 chars
        "format_type": "contrarian",
        "key_takeaways": ["One", "Two"]
    }
    assert validate_llm_output(invalid_payload) is True
    assert len(invalid_payload["hook"]) == 280
    assert invalid_payload["hook"].endswith("...")


def test_validate_llm_output_invalid_format():
    invalid_payload = {
        "hook": "Valid hook text",
        "format_type": "invalid_format_type_value",
        "key_takeaways": ["One", "Two"]
    }
    assert validate_llm_output(invalid_payload) is False

def test_validate_llm_output_invalid_takeaways():
    invalid_payload_too_few = {
        "hook": "Valid hook",
        "format_type": "storytelling",
        "key_takeaways": ["Only one takeaway"]
    }
    invalid_payload_too_many = {
        "hook": "Valid hook",
        "format_type": "storytelling",
        "key_takeaways": ["One", "Two", "Three", "Four", "Five"]
    }
    assert validate_llm_output(invalid_payload_too_few) is False
    assert validate_llm_output(invalid_payload_too_many) is False

@pytest.mark.asyncio
async def test_analyze_viral_creator_invalid_url():
    with patch("app.integrations.unipile.client.UnipileClient.validate_creator_url", new_callable=AsyncMock) as mock_val:
        mock_val.return_value = False
        with pytest.raises(HTTPException) as exc_info:
            await analyze_viral_creator("ws_123", "https://invalid-url.com")
        assert exc_info.value.status_code == 400
        assert "Invalid LinkedIn profile URL" in exc_info.value.detail

@pytest.mark.asyncio
async def test_analyze_viral_creator_success():
    with patch("app.integrations.unipile.client.UnipileClient.validate_creator_url", new_callable=AsyncMock) as mock_val, \
         patch("app.integrations.unipile.client.UnipileClient.fetch_creator_profile", new_callable=AsyncMock) as mock_profile, \
         patch("app.integrations.unipile.client.UnipileClient.fetch_creator_posts", new_callable=AsyncMock) as mock_posts, \
         patch("app.services.llm.gateway.llm_gateway.complete", new_callable=AsyncMock) as mock_complete:

        mock_val.return_value = True
        mock_profile.return_value = UnipileCreatorProfile(
            linkedin_url="https://linkedin.com/in/testcreator",
            followers_count=1000,
            avg_engagement_rate=0.05
        )
        
        from datetime import datetime, timezone
        mock_posts.return_value = [
            UnipilePost(
                platform_post_id="post_1",
                post_text="First post text http://example.com test",
                likes=10,
                comments=5,
                reposts=2,
                followers=0,
                posted_at=datetime.now(timezone.utc),
                author_name="Test Creator",
                post_url="https://linkedin.com/post/1"
            )
        ]

        mock_complete.return_value = (
            '{"hook": "First post text test", "format_type": "storytelling", '
            '"key_takeaways": ["Takeaway 1", "Takeaway 2"]}'
        )

        result = await analyze_viral_creator("ws_123", "https://linkedin.com/in/testcreator", limit=50)
        
        assert "posts" in result
        assert len(result["posts"]) == 1
        post = result["posts"][0]
        assert post["platform_post_id"] == "post_1"
        assert post["followers"] == 1000
        assert post["engagement_score"] == 10 + (5 * 2) + (2 * 3)
        assert post["analysis"] is not None
        assert post["analysis"]["format_type"] == "storytelling"
        assert result["llm_meta"]["status"] == "success"
