from app.services.scoring import compute_engagement_score, compute_engagement_rate, compute_outlier_score, score_posts, PostMetrics
from app.services.nlp.hook_extractor import extract_hook_and_keywords, detect_format, sanitize_post_text

def test_scoring_formula():
    eng_score = compute_engagement_score(likes=10, comments=5, reposts=2)
    assert eng_score == 10 + (5 * 2) + (2 * 3)

def test_zero_followers_guard():
    eng_score = 100.0
    rate = compute_engagement_rate(eng_score, followers=0)
    assert rate == 100.0  # max(0, 1) -> 1 -> 100/1 = 100

def test_zero_avg_rate_guard():
    eng_rate = 0.5
    outlier = compute_outlier_score(eng_rate, creator_avg_rate=0.0)
    assert outlier == 0.5 / 0.0001

def test_hook_extraction_list_post():
    text = "First sentence is here. Second sentence. Third sentence."
    result = extract_hook_and_keywords(text)
    assert result.hook == "First sentence is here."

def test_hook_extraction_story_post():
    text = "Story time.\nLast year I struggled.\nNow I don't."
    result = extract_hook_and_keywords(text)
    assert result.hook == "Story time."

def test_format_detection():
    assert detect_format("• One\n• Two\n• Three") == "list"
    assert detect_format("I remember when I started...") == "short" # actually story, but length < 300 triggers short first. Wait, let's test specific logic.
    story_text = "I remember when I started..." + "x" * 300 # pad to > 300
    assert detect_format(story_text) == "story"

def test_sanitize_post_text():
    text = "Hello\x00World"
    sanitized = sanitize_post_text(text)
    assert "\x00" not in sanitized
    assert "World" in sanitized
