import os
import httpx
from enum import Enum

class LLMProvider(str, Enum):
    GEMINI = "GEMINI"
    CLAUDE = "CLAUDE"
    OPENAI = "OPENAI"

class LLMGateway:
    """Single gateway for all LLM interactions. Switch provider via LLM_PROVIDER env var."""
    
    def __init__(self):
        # Default to OPENAI to be safe if env vars are missing during test collection
        self.provider = LLMProvider(os.environ.get("LLM_PROVIDER", "OPENAI"))
        self._api_key = os.environ.get("LLM_API_KEY", "")
    
    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Route to the configured provider. Returns text response."""
        if not self._api_key:
            # Fallback for local testing if not configured
            return '{"hooks": ["Hook 1", "Hook 2", "Hook 3", "Hook 4", "Hook 5"]}'
            
        if self.provider == LLMProvider.GEMINI:
            return await self._call_gemini(system_prompt, user_prompt)
        elif self.provider == LLMProvider.CLAUDE:
            return await self._call_claude(system_prompt, user_prompt)
        elif self.provider == LLMProvider.OPENAI:
            return await self._call_openai(system_prompt, user_prompt)
        
        return "{}"
    
    async def _call_gemini(self, system: str, user: str) -> str:
        # Gemini via Google Generative Language API v1beta (generateContent)
        model = os.environ.get("LLM_GEMINI_MODEL", "gemini-2.5-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self._api_key}"
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": user}]
                }
            ],
            "systemInstruction": {
                "parts": [{"text": system}]
            },
            "generationConfig": {
                "temperature": 0.7,
                "maxOutputTokens": 8192,
                "responseMimeType": "application/json"
            }
        }
        async with httpx.AsyncClient(verify=True, timeout=60.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code >= 400:
                print(resp.text)
                resp.raise_for_status()
            data = resp.json()
            print(data)
            candidate = data["candidates"][0]
            if "content" in candidate and isinstance(candidate["content"], dict):
                parts = candidate["content"].get("parts", [])
                if parts and isinstance(parts[0], dict):
                    return parts[0].get("text", "")
            return ""
    
    async def _call_claude(self, system: str, user: str) -> str:
        # Anthropic Messages API
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        payload = {
            "model": "claude-3-5-sonnet-20240620",
            "system": system,
            "messages": [{"role": "user", "content": user}],
            "max_tokens": 1024,
            "temperature": 0.7
        }
        async with httpx.AsyncClient(verify=True, timeout=30.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["content"][0]["text"]
    
    async def _call_openai(self, system: str, user: str) -> str:
        # OpenAI Chat Completions API (also works for Groq)
        url = os.environ.get("LLM_OPENAI_BASE_URL", "https://api.openai.com/v1/chat/completions")
        model = os.environ.get("LLM_OPENAI_MODEL", "gpt-4o")
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user}
            ],
            "temperature": 0.7,
            "response_format": {"type": "json_object"}
        }
        async with httpx.AsyncClient(verify=True, timeout=30.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

# Module-level singleton — initialized once at startup
llm_gateway = LLMGateway()
