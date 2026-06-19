import os
import httpx
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class LLMProvider(str, Enum):
    GEMINI = "GEMINI"
    CLAUDE = "CLAUDE"
    OPENAI = "OPENAI"
    DEEPSEEK = "DEEPSEEK"

class LLMGateway:
    """Single gateway for all LLM interactions. Supporting sequential fallback."""
    
    def __init__(self):
        self.provider = LLMProvider(os.environ.get("LLM_PROVIDER", "OPENAI"))
    
    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Route to the configured provider with automatic failover chain."""
        env_mode = os.environ.get("ENV", "local").lower()
        
        # 1. Local environment bypass -> Strictly use Gemini
        if env_mode == "local":
            logger.info("Local environment detected. Routing strictly to Gemini.")
            gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("LLM_API_KEY", "")
            if not gemini_key:
                # Local mock fallback if no keys at all
                return '{"hooks": ["Hook 1", "Hook 2", "Hook 3", "Hook 4", "Hook 5"]}'
            try:
                return await self._call_gemini(system_prompt, user_prompt, gemini_key)
            except Exception as e:
                logger.error(f"Gemini call failed in local environment: {e}")
                raise e

        # 2. Dev / Production failover chain:
        # Chain: GPT-5 Mini -> Deepseek V3 -> Claude Sonnet 4 -> Gemini -> Error
        errors = []

        # Step A: GPT-5 Mini
        gpt5_key = os.environ.get("GPT5_MINI_API_KEY") or os.environ.get("OPENAI_API_KEY")
        disable_gpt5 = os.environ.get("DISABLE_GPT5_MINI", "false").lower() == "true"
        if gpt5_key and not disable_gpt5:
            try:
                logger.info("Attempting GPT-5 mini...")
                return await self._call_gpt5_mini(system_prompt, user_prompt, gpt5_key)
            except Exception as e:
                err_msg = f"GPT-5 mini failed: {e}"
                logger.warning(err_msg)
                errors.append(err_msg)
        else:
            logger.info("GPT-5 mini skipped (disabled or key missing)")

        # Step B: Deepseek V3
        deepseek_key = os.environ.get("DEEPSEEK_API_KEY")
        disable_deepseek = os.environ.get("DISABLE_DEEPSEEK_V3", "false").lower() == "true"
        if deepseek_key and not disable_deepseek:
            try:
                logger.info("Attempting Deepseek V3...")
                return await self._call_deepseek_v3(system_prompt, user_prompt, deepseek_key)
            except Exception as e:
                err_msg = f"Deepseek V3 failed: {e}"
                logger.warning(err_msg)
                errors.append(err_msg)
        else:
            logger.info("Deepseek V3 skipped (disabled or key missing)")

        # Step C: Claude Sonnet 4
        claude_key = os.environ.get("CLAUDE_API_KEY")
        disable_claude = os.environ.get("DISABLE_CLAUDE_SONNET4", "false").lower() == "true"
        if claude_key and not disable_claude:
            try:
                logger.info("Attempting Claude Sonnet 4...")
                return await self._call_claude_sonnet4(system_prompt, user_prompt, claude_key)
            except Exception as e:
                err_msg = f"Claude Sonnet 4 failed: {e}"
                logger.warning(err_msg)
                errors.append(err_msg)
        else:
            logger.info("Claude Sonnet 4 skipped (disabled or key missing)")

        # Step D: Gemini Fallback
        gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("LLM_API_KEY", "")
        if gemini_key:
            try:
                logger.info("Attempting Gemini as final fallback...")
                return await self._call_gemini(system_prompt, user_prompt, gemini_key)
            except Exception as e:
                err_msg = f"Gemini fallback failed: {e}"
                logger.error(err_msg)
                errors.append(err_msg)
        else:
            logger.info("Gemini skipped (key missing)")

        raise RuntimeError(f"All LLM providers in fallback chain failed or were disabled. Errors: {'; '.join(errors)}")

    async def _call_gpt5_mini(self, system: str, user: str, api_key: str) -> str:
        url = os.environ.get("GPT5_MINI_BASE_URL", "https://api.openai.com/v1/chat/completions")
        model = os.environ.get("GPT5_MINI_MODEL", "gpt-4o-mini")
        headers = {
            "Authorization": f"Bearer {api_key}",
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

    async def _call_deepseek_v3(self, system: str, user: str, api_key: str) -> str:
        url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1/chat/completions")
        model = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
        headers = {
            "Authorization": f"Bearer {api_key}",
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

    async def _call_claude_sonnet4(self, system: str, user: str, api_key: str) -> str:
        url = os.environ.get("CLAUDE_BASE_URL", "https://api.anthropic.com/v1/messages")
        model = os.environ.get("CLAUDE_MODEL", "claude-3-5-sonnet-20241022")
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        payload = {
            "model": model,
            "system": system,
            "messages": [{"role": "user", "content": user}],
            "max_tokens": 4096,
            "temperature": 0.7
        }
        async with httpx.AsyncClient(verify=True, timeout=30.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["content"][0]["text"]

    async def _call_gemini(self, system: str, user: str, api_key: str) -> str:
        model = os.environ.get("LLM_GEMINI_MODEL", "gemini-2.5-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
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
                resp.raise_for_status()
            data = resp.json()
            candidate = data["candidates"][0]
            if "content" in candidate and isinstance(candidate["content"], dict):
                parts = candidate["content"].get("parts", [])
                if parts and isinstance(parts[0], dict):
                    return parts[0].get("text", "")
            return "{}"

# Module-level singleton — initialized once at startup
llm_gateway = LLMGateway()

