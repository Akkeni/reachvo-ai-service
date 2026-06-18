from app.services.nlp.sanitizer import scrub_pii

def test_scrub_pii_email():
    text = "Hello, my email is test.user@domain.com, please contact me there."
    expected = "Hello, my email is [EMAIL_REDACTED], please contact me there."
    assert scrub_pii(text) == expected

def test_scrub_pii_token():
    text = "Here is the key: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
    expected = "Here is the key: [TOKEN_REDACTED]"
    assert scrub_pii(text) == expected

def test_scrub_pii_phone():
    text = "Call me at +1-555-0199 or 555-555-5555. Do not call at 1234."
    # 1234 has only 4 digits, shouldn't be redacted.
    expected = "Call me at [PHONE_REDACTED] or [PHONE_REDACTED]. Do not call at 1234."
    assert scrub_pii(text) == expected

def test_scrub_pii_url():
    text = "Visit my profile: https://linkedin.com/in/testuser for details."
    expected = "Visit my profile: [URL_REDACTED] for details."
    assert scrub_pii(text) == expected
