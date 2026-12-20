from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

import os, time
from collections import defaultdict, deque
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from predictor import analyze
import calibration

app = FastAPI(title="X Post Predictor")
FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "index.html"


class PredictIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    followers: int = Field(ge=0)
    niche: str = "general"


class Actual(BaseModel):
    likes: int = Field(ge=0)
    replies: int = Field(ge=0)
    reposts: int = Field(ge=0)
    impressions: int = Field(ge=0)


class LogIn(BaseModel):
    text: str
    followers: int
    score: float
    base_likes: float
    predicted: dict
    actual: Actual


# Simple in-memory rate limit per visitor IP (resets if the server restarts)
LIMIT = int(os.getenv("RATE_LIMIT_PER_HOUR", "20"))
hits: dict[str, deque] = defaultdict(deque)


def check_rate(request: Request):
    ip = (request.headers.get("x-forwarded-for") or request.client.host or "?").split(",")[0].strip()
    now, q = time.time(), hits[ip]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= LIMIT:
        wait = int(3600 - (now - q[0])) // 60 + 1
        raise HTTPException(429, f"Rate limit reached ({LIMIT}/hour). Try again in {wait} min.")
    q.append(now)


@app.post("/predict")
def predict(body: PredictIn, request: Request):
    check_rate(request)
    try:
        return analyze(body.text, body.followers, body.niche)
    except Exception as e:
        raise HTTPException(500, f"Analysis failed: {e}")


@app.post("/log")
def log(body: LogIn):
    entry = body.model_dump()
    entry["logged_at"] = datetime.now(timezone.utc).isoformat()
    calibration.save(entry)
    return {"calibrated_on": calibration.factors()["n"]}


@app.get("/calibration")
def get_calibration():
    return calibration.factors()


@app.get("/")
def home():
    return FileResponse(FRONTEND)


@app.api_route("/{full_path:path}", methods=["GET", "POST"])
def fallback(full_path: str, request: Request):
    # Serve the page for any unknown GET (handles hosting path quirks); report anything else.
    if request.method == "GET" and FRONTEND.exists():
        return FileResponse(FRONTEND)
    raise HTTPException(404, {"error": "Not Found", "path": request.url.path,
                              "frontend_exists": FRONTEND.exists(), "frontend_path": str(FRONTEND)})
