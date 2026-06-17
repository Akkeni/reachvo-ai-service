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
