"""Simple rule-based features extracted from a post."""
import re

def extract_features(text: str) -> dict:
    lines = [l for l in text.strip().splitlines() if l.strip()]
    words = text.split()
    return {
        "chars": len(text),
        "words": len(words),
        "lines": len(lines),
        "hashtags": len(re.findall(r"#\w+", text)),
        "mentions": len(re.findall(r"@\w+", text)),
        "has_link": bool(re.search(r"https?://", text)),
        "has_question": "?" in text,
        "has_numbers": bool(re.search(r"\d", text)),
        "emojis": len(re.findall(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", text)),
        "first_line": lines[0] if lines else "",
    }
