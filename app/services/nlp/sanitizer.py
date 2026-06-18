import re

# Compiled regex patterns for PII scrubbing
_EMAIL_RE = re.compile(r'[\w\.-]+@[\w\.-]+\.\w+')
_PHONE_RE = re.compile(r'\+?\d{1,4}[-.\s]?\(?\d{1,3}?\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}')
_BEARER_TOKEN_RE = re.compile(r'bearer\s+[a-zA-Z0-9_\-\.\~]+', re.IGNORECASE)
_URL_RE = re.compile(r'https?://[^\s]+')

def scrub_pii(text: str) -> str:
    """
    Sanitizes personal/identifiable data (PII) like emails, phone numbers, 
    Authorization/Bearer tokens, and URLs before sending payload to external LLM providers.
    """
    if not text:
        return text
    
    # 1. Scrub emails
    text = _EMAIL_RE.sub('[EMAIL_REDACTED]', text)
    
    # 2. Scrub Bearer tokens
    text = _BEARER_TOKEN_RE.sub('[TOKEN_REDACTED]', text)
    
    # 3. Scrub URLs
    text = _URL_RE.sub('[URL_REDACTED]', text)
    
    # 4. Scrub phone numbers (only match if >= 7 digits to prevent matching standard IDs/numbers)
    # We find candidates and verify digit count
    def phone_repl(match):
        val = match.group(0)
        digits_only = re.sub(r'\D', '', val)
        if len(digits_only) >= 7:
            return '[PHONE_REDACTED]'
        return val

    text = _PHONE_RE.sub(phone_repl, text)
    
    return text
