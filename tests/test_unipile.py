# pyrefly: ignore [missing-import]
import pytest
import os
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient
from datetime import datetime
from main import app

# Initialize test client
client = TestClient(app)

class MockReactionObject:
    def __init__(self, reaction: str, count: int):
        self.reaction = reaction
        self.count = count

class MockAuthorObject:
    def __init__(self, name: str):
        self.name = name

class MockPostObject:
    def __init__(self, post_id: str, text: str, title: str, share_url: str, created_at: str, comments_counter: int, reposts_counter: int, reactions_counter: list):
        self.id = post_id
        self.text = text
        self.title = title
        self.share_url = share_url
        self.created_at = created_at
        self.comments_counter = comments_counter
        self.reposts_counter = reposts_counter
        self.reactions_counter = reactions_counter
        self.author = MockAuthorObject("Alice Founder")

class MockProfileResponse:
    def __init__(self, name: str, headline: str, connections_count: int, avg_engagement_rate: float):
        self.name = name
        self.headline = headline
        self.connections_count = connections_count
        self.avg_engagement_rate = avg_engagement_rate
        self.profile_picture = "https://avatar.example.com/alice"

class MockAccountsResponse:
    def __init__(self, account_id: str, provider: str):
        self.id = account_id
        self.provider = provider

@pytest.fixture
def auth_headers():
    secret = os.environ.get("INTERNAL_API_SECRET", "test-secret")
    return {"Authorization": f"Bearer {secret}"}

@patch.dict(os.environ, {"INTERNAL_API_SECRET": "test-secret", "UNIPILE_API_KEY": "test-api-key"})
@patch("unipile.ApiClient")
@patch("unipile.PostsApi")
@patch("unipile.AccountsApi")
@patch("unipile.UsersApi")
def test_ingest_creator_posts_success(mock_users_api, mock_accounts_api, mock_posts_api, mock_api_client, auth_headers):
    # Mock Accounts
    mock_acc_instance = MagicMock()
    mock_accounts_api.return_value = mock_acc_instance
    mock_accounts_response = MagicMock()
    mock_accounts_response.data = [MockAccountsResponse("acc_123", "LINKEDIN")]
    mock_acc_instance.get_accounts.return_value = mock_accounts_response
    mock_acc_instance.list_accounts.return_value = mock_accounts_response

    # Mock Posts
    mock_posts_instance = MagicMock()
    mock_posts_api.return_value = mock_posts_instance
    mock_posts_response = MagicMock()
    mock_posts_response.data = [
        MockPostObject(
            post_id="post_999",
            text="Check out this post!",
            title="My Post Title",
            share_url="https://linkedin.com/post/999",
            created_at="2026-06-17T07:29:21Z",
            comments_counter=5,
            reposts_counter=2,
            reactions_counter=[MockReactionObject("LIKE", 12)]
        )
    ]
    mock_posts_instance.get_posts_list.return_value = mock_posts_response

    # Mock Profile (for enrichment)
    mock_users_instance = MagicMock()
    mock_users_api.return_value = mock_users_instance
    mock_users_instance.get_user_profile.return_value = MockProfileResponse(
        name="Alice Founder",
        headline="Founder @ TechCorp",
        connections_count=15000,
        avg_engagement_rate=0.035
    )

    # Request payload
    payload = {
        "workspace_id": "ws_123",
        "creator_id": "creator_123",
        "linkedin_url": "https://linkedin.com/in/alice-founder",
        "limit": 10
    }

    headers = {"Authorization": f"Bearer {os.environ.get('INTERNAL_API_SECRET')}"}
    response = client.post("/internal/ingest/creator-posts", json=payload, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert len(data["posts"]) == 1
    assert data["posts"][0]["platform_post_id"] == "post_999"
    assert data["posts"][0]["likes"] == 12
    assert data["posts"][0]["comments"] == 5
    assert data["posts"][0]["reposts"] == 2
    assert data["avgEngagementRate"] == 0.035
