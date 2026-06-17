import time
import json
import re
from pathlib import Path
from fastapi import HTTPException
from app.services.llm.gateway import llm_gateway

class HookGeneratorService:
    @staticmethod
    async def generate_hooks_variants(topic: str, persona: str, viral_hooks: list[str]) -> tuple[list[str], str, float, str | None]:
        """
        Coordinates prompt construction, LLM execution, response parsing, and error fallback.
        Returns:
            (hooks_list, provider_name, latency_ms, error_message)
        """
        prompt_path = Path(__file__).parent.parent / "prompts" / "hook_generation" / "v1.md"
        if not prompt_path.exists():
            raise HTTPException(status_code=500, detail="Prompt template not found")
            
        template = prompt_path.read_text()
        
        # Parse prompt template
        try:
            parts = template.split("System:\n")[1].split("User:\n")
            system_prompt = parts[0].strip()
            user_prompt_template = parts[1].strip()
        except IndexError:
            system_prompt = "You are a helpful assistant."
            user_prompt_template = template

        user_prompt = user_prompt_template.format(
            topic=topic,
            persona=persona,
            viral_hooks="\n".join(f"- {h}" for h in viral_hooks),
            pattern_summary="Hooks that grab attention using numbers or strong assertions."
        )
        
        start_time = time.time()
        error_msg = None
        
        try:
            response_text = await llm_gateway.complete(system_prompt, user_prompt)
            # Parse JSON block from response
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                 data = json.loads(json_match.group(0))
            else:
                 data = json.loads(response_text)
                 
            hooks = data.get("hooks", [])
            if not isinstance(hooks, list) or len(hooks) != 5:
                # Fallback if structure is wrong
                hooks = [f"Generated Hook {i}" for i in range(1, 6)]
        except Exception as e:
            error_msg = str(e)
            hooks = [f"Fallback Hook {i}" for i in range(1, 6)]

        latency_ms = (time.time() - start_time) * 1000
        return hooks[:5], llm_gateway.provider.value, latency_ms, error_msg
