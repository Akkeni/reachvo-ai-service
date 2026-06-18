from fastapi.testclient import TestClient
import pytest
import os
from unittest.mock import patch, AsyncMock
from main import app

client = TestClient(app)

def test_ingest_endpoint_no_auth():
    response = client.post("/internal/ingest/creator-posts", json={})
    assert response.status_code == 403 # Missing credentials

def test_viral_finder_endpoint_no_auth():
    response = client.post("/internal/analyze/viral-finder", json={})
    assert response.status_code == 403

def test_hook_generator_no_auth():
    response = client.post("/internal/generate/hooks", json={})
    assert response.status_code == 403

@pytest.mark.asyncio
async def test_llm_gateway_gemini_routing():
    with patch.dict(os.environ, {"LLM_PROVIDER": "GEMINI", "LLM_API_KEY": "test"}):
        from app.services.llm.gateway import LLMGateway
        gateway = LLMGateway()
        assert gateway.provider == "GEMINI"

@pytest.mark.asyncio
async def test_llm_gateway_claude_routing():
    with patch.dict(os.environ, {"LLM_PROVIDER": "CLAUDE", "LLM_API_KEY": "test"}):
        from app.services.llm.gateway import LLMGateway
        gateway = LLMGateway()
        assert gateway.provider == "CLAUDE"

@pytest.mark.asyncio
async def test_llm_gateway_openai_routing():
    with patch.dict(os.environ, {"LLM_PROVIDER": "OPENAI", "LLM_API_KEY": "test"}):
        from app.services.llm.gateway import LLMGateway
        gateway = LLMGateway()
        assert gateway.provider == "OPENAI"

def test_hook_generator_success_mocked():
    secret = os.environ.get("INTERNAL_API_SECRET", "test-secret")
    headers = {"Authorization": f"Bearer {secret}"}
    with patch("app.services.llm.gateway.llm_gateway.complete", new_callable=AsyncMock) as mock_complete, \
         patch("app.integrations.unipile.client.UnipileClient.fetch_creator_profile", new_callable=AsyncMock) as mock_fetch:
        mock_complete.return_value = '{"hooks": ["Hook 1", "Hook 2", "Hook 3", "Hook 4", "Hook 5"]}'
        from app.integrations.unipile.models import UnipileCreatorProfile
        mock_fetch.return_value = UnipileCreatorProfile(
            linkedin_url="https://linkedin.com/in/justinwelsh",
            headline="Founder",
            raw_metadata={"experience": [], "skills": []}
        )
        
        payload = {
            "workspace_id": "ws_123",
            "topic": "Scaling modern B2B SaaS startup teams",
            "linkedin_url": "https://linkedin.com/in/justinwelsh",
            "target_audience": "Founders",
            "tone": "professional",
            "posts": [
                {"id": "post_1", "post_text": "AI tools list. Read more.", "outlier_score": 2.5},
                {"id": "post_2", "post_text": "Why B2B SaaS is growing. Here is why.", "outlier_score": 1.5}
            ]
        }
        
        response = client.post("/internal/generate/hooks", json=payload, headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data["hooks"]) == 5
        assert data["hooks"][0]["hook"] == "Hook 1"
        assert data["hooks"][0]["engagement_prediction"] == 1.0


