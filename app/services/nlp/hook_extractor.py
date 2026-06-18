# pyrefly: ignore [missing-import]
import spacy
# pyrefly: ignore [missing-import]
from keybert import KeyBERT
from pydantic import BaseModel

class HookResult(BaseModel):
    hook: str
    keywords: list[str]

# Loaded once at startup — no per-request model loading
try:
    _nlp = spacy.load("en_core_web_sm")
except OSError:
    import sys
    print("Warning: en_core_web_sm not found. Run 'python -m spacy download en_core_web_sm'", file=sys.stderr)
    _nlp = spacy.blank("en") # fallback for tests

_kw_model = KeyBERT()  # Uses all-MiniLM-L6-v2 from sentence-transformers (local)

def extract_hook_and_keywords(post_text: str) -> HookResult:
    """
    1. spaCy: segment post into sentences
    2. Return the highest-scoring sentence as the hook (first sentence)
    3. Return top 3 keywords for the post
    
    PII Note: post_text is LinkedIn public content, not user PII.
    Author names are never passed into this function.
    """
    # Sanitize: strip any injected control characters before NLP
    clean_text = sanitize_post_text(post_text)
    
    doc = _nlp(clean_text)
    sentences = [s.text.strip() for s in doc.sents if s.text.strip()]
    hook = sentences[0] if sentences else clean_text[:150]
    
    # KeyBERT: extract top 3 keywords from the full post text
    keywords = _kw_model.extract_keywords(
        clean_text,
        keyphrase_ngram_range=(1, 2),
        top_n=3,
        stop_words="english",
    )
    keyword_list = [kw for kw, _ in keywords]
    
    return HookResult(hook=hook, keywords=keyword_list)

def detect_format(post_text: str) -> str:
    """Heuristic format detection — no ML required."""
    text = post_text.strip()
    lines = text.split('\n')
    list_indicators = sum(1 for l in lines if l.strip().startswith(('•', '-', '→', '→')) 
                          or (l.strip()[:3].replace('.','').isdigit()))
    if list_indicators >= 3:
        return "list"
    if len(text) < 300:
        return "short"
    if any(phrase in text.lower() for phrase in ["i remember", "last year", "story time", "true story"]):
        return "story"
    return "long"

def sanitize_post_text(text: str) -> str:
    """Strip control characters and limit length — prompt injection defense."""
    import re
    text = re.sub(r'[\x00-\x1f\x7f]', ' ', text)
    return text[:4000]  # Hard cap
