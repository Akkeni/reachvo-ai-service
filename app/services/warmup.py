import random
import json
import re
from app.services.llm.gateway import llm_gateway

TOPICS = [
    "following up on a phone call",
    "asking a quick question about a project design",
    "scheduling a brief sync for next week",
    "sharing an interesting industry article or news",
    "recap of the marketing align call",
    "reviewing proposal adjustments",
    "checking feedback on the onboarding workflow",
    "syncing on Q3 timeline planning",
    "updates on the API integration test",
    "collaboration feedback and next steps",
    "sharing positive client feedback",
    "questions on budget estimation"
]

class WarmupService:
    @staticmethod
    async def generate_starter() -> dict:
        """
        Generates highly natural organic email starter content.
        """
        random_topic = random.choice(TOPICS)
        random_seed = random.randint(1, 10000)

        system_prompt = (
            "You are a professional copywriter. Write a realistic, organic business email thread starter "
            "in JSON format containing a 'subject' and a 'body'. Do not include placeholders like '[Your Name]', "
            "'[Company Name]', or brackets of any kind. Keep it under 120 words, natural, and completely free of "
            "spammy sales-pitch keywords."
        )

        user_prompt = (
            f"Write a realistic, organic business email thread starter about: '{random_topic}'. "
            f"Random Seed: {random_seed} (Do not mention the seed. Ensure the content is completely unique). "
            "Keep the response strictly in this JSON format:\n"
            "{\n"
            "  \"subject\": \"<organic subject line>\",\n"
            "  \"body\": \"<organic email body>\"\n"
            "}"
        )

        try:
            response_text = await llm_gateway.complete(system_prompt, user_prompt)
            
            # Parse JSON block
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group(0))
            else:
                data = json.loads(response_text)
                
            subject = data.get("subject", "").strip()
            body = data.get("body", "").strip()
            
            if not subject or not body:
                raise ValueError("Empty subject or body returned from LLM")
                
            return {"subject": subject, "body": body}

        except Exception as e:
            # Fallback to static copy
            return {
                "subject": "Syncing up this week",
                "body": "Hi,\n\nHope all is well. I was reviewing our project notes from last week and wanted to see if we're still on track for the milestones. Let me know if you'd like to schedule a quick call to align.\n\nBest,\nJordan"
            }

    @staticmethod
    async def generate_reply(subject: str, body: str) -> dict:
        """
        Generates a realistic context-aware reply to an existing warmup thread.
        """
        system_prompt = (
            "You are a professional business partner replying to an email. Write a brief, organic, "
            "and positive reply to the email in JSON format containing a 'reply_body'. Keep the reply "
            "extremely natural, friendly, positive, under 50 words, and do not use placeholders or brackets."
        )

        user_prompt = (
            f"Here is the email to reply to:\n"
            f"Subject: {subject}\n"
            f"Body: {body}\n\n"
            "Keep the response strictly in this JSON format:\n"
            "{\n"
            "  \"reply_body\": \"<reply body here>\"\n"
            "}"
        )

        try:
            response_text = await llm_gateway.complete(system_prompt, user_prompt)
            
            # Parse JSON block
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group(0))
            else:
                data = json.loads(response_text)
                
            reply_body = data.get("reply_body", "").strip()
            
            if not reply_body:
                raise ValueError("Empty reply_body returned from LLM")
                
            return {"reply_body": reply_body}

        except Exception as e:
            # Fallback to static reply
            return {
                "reply_body": "Thanks for checking in! That sounds perfect. Let's connect on Thursday afternoon if you're free."
            }
