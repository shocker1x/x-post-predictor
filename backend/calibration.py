"""Stores real post results and learns per-account correction factors from them."""
import json, os, statistics
from pathlib import Path

# Vercel's file system is read-only except /tmp (which is wiped between cold starts)
FILE = (Path("/tmp") if os.getenv("VERCEL") else Path(__file__).resolve().parent.parent / "data") / "results.json"
PRIOR = 5  # how many logged posts before real data outweighs the default formula


def load() -> list:
    return json.loads(FILE.read_text()) if FILE.exists() else []


def save(entry: dict) -> None:
    FILE.parent.mkdir(exist_ok=True)
    rows = load(); rows.append(entry)
    FILE.write_text(json.dumps(rows, indent=2))


def factors() -> dict:
    """Returns multipliers (1.0 = no change) blended toward real data as more posts are logged."""
    rows = [r for r in load() if r["actual"]["likes"] > 0 and r["base_likes"] > 0]
    n = len(rows)
    out = {"n": n, "likes": 1.0, "replies": None, "reposts": None, "impressions": None}
    if not n:
        return out
    w = n / (n + PRIOR)
    blend = lambda real, default: w * real + (1 - w) * default
    out["likes"] = blend(statistics.median(r["actual"]["likes"] / r["base_likes"] for r in rows), 1.0)
    # real ratios per like; only used once we have a few posts
    if n >= 3:
        for k in ("replies", "reposts", "impressions"):
            out[k] = (statistics.median(r["actual"][k] / r["actual"]["likes"] for r in rows), w)
    return out
