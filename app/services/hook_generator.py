import time
import json
import re
import os
from pathlib import Path
from fastapi import HTTPException
from app.services.llm.gateway import llm_gateway
from app.integrations.unipile.client import unipile_client
from app.services.nlp.hook_clusterer import HookClusterer

from app.services.nlp.sanitizer import scrub_pii

def sanitize_for_ai(text: str) -> str:
    """
    Strips potential PII (emails, phone numbers, and URLs)
    before sending text to LLMs to preserve privacy.
    """
    return scrub_pii(text)

FRAMEWORK_GUIDELINES = {
    "curiosity": "FRAMEWORK - CURIOSITY GAP: Withhold the core information to create an information gap. Reveal the outcome/achievement but not the mechanism. (e.g. 'We discovered one shift that changed our entire GTM...')",
    "contrarian": "FRAMEWORK - CONTRARIAN DECLARATION: Challenge a widely accepted industry myth or best practice with a bold, opposing claim. (e.g. 'Stop hiring sales reps at $100k ARR. It's a mistake.')",
    "authority": "FRAMEWORK - ESTABLISHED AUTHORITY: Establish direct credibility using concrete credentials, scale, or process first. (e.g. 'After scaling 30+ early-stage SaaS startups, I noticed one pattern.')",
    "story": "FRAMEWORK - STORYTELLING NARRATIVE: Start with a setting, conflict, and immediate result using short, time-based progress. (e.g. 'Month 8: We ditched outbound. Revenue doubled in 6 months.')",
    "mistake": "FRAMEWORK - CRITICAL MISTAKE WARNING: Warn the target audience against a silent, high-risk point of failure in their operations. (e.g. 'The biggest mistake founders make when shifting to PLG.')",
    "prediction": "FRAMEWORK - FUTURE PREDICTION: Make a bold forecast about an industry trend or shift. (e.g. 'By 2027, outbound sales will be obsolete for deals under $10K ACV.')",
    "hot_take": "FRAMEWORK - PROVOCATIVE HOT TAKE: A strong, opinionated declaration that sparks immediate debate. (e.g. 'The sales-led era is officially over for startups.')",
    "case_study": "FRAMEWORK - METRIC-DRIVEN CASE STUDY: Focus purely on concrete, specific case metrics and outcome stats. (e.g. 'We cut demo volume 70%. Self-serve ARR climbed 45% in 4 months.')",
    "general": "FRAMEWORK - niche observed patterns: Emulate a mix of strong personal declarations, metric-specific claims, and contrarian perspectives."
}

class HookGeneratorService:
    @staticmethod
    async def generate_hooks_variants(
        topic: str,
        linkedin_url: str,
        target_audience: str,
        tone: str,
        posts: list,
        framework: str = "general"
    ) -> tuple[list[dict], str, float, str | None, list[float]]:
        """
        Coordinates fetching creator profile via Unipile, cleaning and building persona context,
        clustering high-scoring posts, formatting prompt, calling LLM, and returning results.
        Returns:
            (hooks_with_scores, provider_name, latency_ms, error_message, cluster_lift_scores)
        """
        start_time = time.time()
        error_msg = None
        hooks_with_scores = []
        cluster_lift_scores = []

        try:
            # 1. Fetch LinkedIn Profile details via Unipile
            profile_data = await unipile_client.fetch_linkedin_profile_details(linkedin_url)
            print('profile data ', profile_data)
            # 2. Extract and sanitize experience, skills, bio for Persona Context
            experience_context = []
            skills_context = []
            
            exps = profile_data.get("experience", [])
            if isinstance(exps, list):
                for exp in exps[:3]:
                    if isinstance(exp, dict):
                        title = exp.get("title")
                        company = exp.get("company")
                        if title and company:
                            experience_context.append(f"{title} at {company}")
                        elif title:
                            experience_context.append(title)
            
            skills = profile_data.get("skills", [])
            if isinstance(skills, list):
                for s in skills[:8]:
                    if isinstance(s, dict):
                        s_name = s.get("name") or s.get("title")
                        if s_name:
                            skills_context.append(s_name)
                    elif isinstance(s, str):
                        skills_context.append(s)

            headline = profile_data.get("headline") or "LinkedIn Creator"
            bio = profile_data.get("bio") or ""
            
            persona_parts = [f"Headline: {headline}"]
            if bio:
                persona_parts.append(f"Bio/Summary: {bio}")
            if experience_context:
                persona_parts.append(f"Recent Experience: {', '.join(experience_context)}")
            if skills_context:
                persona_parts.append(f"Skills: {', '.join(skills_context)}")
                
            persona_context = sanitize_for_ai("\n".join(persona_parts))

            # 3. Cluster posts and get patterns/exemplars
            cluster_res = HookClusterer.cluster_and_rank(posts)
            cluster_lift_scores = cluster_res.cluster_lift_scores
            
            # Format pattern summary and exemplars
            pattern_summary = cluster_res.pattern_summary
            viral_hooks = "\n".join(f"- {h}" for h in cluster_res.top_hooks[:5])
            print('viral hooks ', viral_hooks)
            # 4. Construct prompt from template
            prompt_path = Path(__file__).parent.parent / "prompts" / "hook_generation" / "v1.md"
            if not prompt_path.exists():
                raise HTTPException(status_code=500, detail="Prompt template not found")
                
            template = prompt_path.read_text()
            
            try:
                parts = template.split("System:\n")[1].split("User:\n")
                system_prompt = parts[0].strip()
                user_prompt_template = parts[1].strip()
            except IndexError:
                system_prompt = "You are a helpful LinkedIn content strategist."
                user_prompt_template = template

            # Format framework instructions directly into pattern summary parameter
            framework_key = framework.lower()
            if framework_key in FRAMEWORK_GUIDELINES:
                framework_details = FRAMEWORK_GUIDELINES[framework_key]
            else:
                framework_details = f"FRAMEWORK - CUSTOM: {framework}"
            pattern_summary_with_framework = f"{pattern_summary}\n\nCRITICAL FRAMEWORK RULES FOR ALL 5 HOOKS:\n{framework_details}\nEnsure the hooks match this framework style strictly."

            user_prompt = user_prompt_template.format(
                topic=topic,
                persona=persona_context,
                target_audience=target_audience,
                tone=tone,
                viral_hooks=viral_hooks,
                pattern_summary=pattern_summary_with_framework
            )

            # 5. Call LLM
            response_text = await llm_gateway.complete(system_prompt, user_prompt)
            
            # Parse JSON block
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                 data = json.loads(json_match.group(0))
            else:
                 data = json.loads(response_text)
                 
            raw_hooks = data.get("hooks", [])
            if not isinstance(raw_hooks, list) or not raw_hooks:
                raw_hooks = [f"Generated Hook {i}" for i in range(1, 6)]
            
            # 6. Assign predicted engagement score using cluster lift scores (normalized)
            # Default average lift as fallback prediction base
            base_score = 0.5
            if cluster_lift_scores:
                max_lift = max(cluster_lift_scores) if max(cluster_lift_scores) > 0 else 1.0
            else:
                max_lift = 1.0

            for idx, hook in enumerate(raw_hooks[:5]):
                # Distribute cluster lift score or fallback to decreasing prediction based on index
                if idx < len(cluster_lift_scores):
                    prediction = min(1.0, max(0.0, cluster_lift_scores[idx] / max_lift))
                else:
                    prediction = max(0.1, base_score - (idx * 0.1))
                
                hooks_with_scores.append({
                    "hook": hook,
                    "engagement_prediction": round(prediction, 2)
                })

        except Exception as e:
            error_msg = str(e)
            # Safe fallback response
            hooks_with_scores = [
                {"hook": f"Fallback Hook {i} (check system logs for details)", "engagement_prediction": 0.5}
                for i in range(1, 6)
            ]

        latency_ms = (time.time() - start_time) * 1000
        return hooks_with_scores, llm_gateway.provider.value, latency_ms, error_msg, cluster_lift_scores
