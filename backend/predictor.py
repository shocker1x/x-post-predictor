"""Scores a post with Claude, then turns the score into engagement estimates."""
import json, re
from features import extract_features
from calibration import factors
from llm import complete

PROMPT = """You are an expert on what performs well on X (Twitter).
Score this draft post for an account with {followers} followers in the "{niche}" niche.

Post:
\"\"\"{text}\"\"\"

Measured features: {features}

Known rules: strong first-line hooks win; external links get reach-penalized;
more than 2 hashtags looks spammy; specific numbers and contrarian takes do well;
questions drive replies; walls of text underperform.
Don't underrate casual, personal or relatable posts: real people often engage with
them more than with polished ones.

Also rate separately:
- conversation: how much it invites replies (questions, opinions, personal updates, hot takes)
- shareability: how much people would repost it to their own followers (useful, funny, insightful, quotable)

Return ONLY JSON, no other text:
{{
  "score": <0-100 overall>,
  "conversation": <0-10>,
  "shareability": <0-10>,
  "breakdown": {{"hook": <0-10>, "clarity": <0-10>, "novelty": <0-10>, "emotion": <0-10>, "format": <0-10>, "niche_fit": <0-10>}},
  "strengths": ["..."],
  "weaknesses": ["..."],
  "rewrites": [{{"text": "...", "score": <0-100>, "conversation": <0-10>, "shareability": <0-10>, "why": "..."}}, (exactly 3)]
}}"""


def base_likes(score: float, followers: int) -> float:
    # ~0.5% of followers like a score-50 post, doubling every +15 points
    return max(followers, 50) * 0.005 * 2 ** ((score - 50) / 15)


def estimate(score: float, followers: int, conversation: float = 5, shareability: float = 5, cal: dict | None = None) -> dict:
    cal = cal or factors()
    likes = base_likes(score, followers) * cal["likes"]
    c, s = conversation / 10, shareability / 10

    # default ratios per like, driven by Claude's conversation/shareability ratings
    reply_ratio = 0.05 + 0.25 * c        # 0.05 – 0.30
    repost_ratio = 0.15 * s ** 1.5       # 0 – 0.15, drops fast for non-shareable posts
    view_ratio = 60

    def mix(default, key):
        real = cal.get(key)
        return default if not real else real[1] * real[0] + (1 - real[1]) * default

    reply_ratio, repost_ratio, view_ratio = mix(reply_ratio, "replies"), mix(repost_ratio, "reposts"), mix(view_ratio, "impressions")
    r = lambda x: max(0, round(x))
    lo, hi = likes * 0.6, likes * 1.6
    return {
        "likes": [r(lo), r(hi)],
        "replies": [r(lo * reply_ratio * 0.7), r(hi * reply_ratio * 1.3)],
        "reposts": [r(lo * repost_ratio * 0.5), r(hi * repost_ratio * 1.3)],
        "impressions": [r(lo * view_ratio * 0.7), r(hi * view_ratio * 1.4)],
    }


def analyze(text: str, followers: int, niche: str) -> dict:
    feats = extract_features(text)
    raw = complete(PROMPT.format(
        text=text, followers=followers, niche=niche,
        features=json.dumps({k: v for k, v in feats.items() if k != "first_line"})))
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise ValueError("Claude did not return JSON")
    data = json.loads(m.group(0))

    cal = factors()
    conv, share = data.get("conversation", 5), data.get("shareability", 5)
    data["prediction"] = estimate(data["score"], followers, conv, share, cal)
    data["base_likes"] = base_likes(data["score"], followers)
    for rw in data.get("rewrites", []):
        rw["prediction"] = estimate(rw["score"], followers, rw.get("conversation", conv), rw.get("shareability", share), cal)
    data["calibrated_on"] = cal["n"]
    data["features"] = feats
    return data
