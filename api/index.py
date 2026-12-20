"""Vercel entry point: exposes the FastAPI app from backend/."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from main import app as fastapi_app  # noqa: E402

PREFIX = "/api/index"


async def app(scope, receive, send):
    # Vercel's rewrite can deliver requests as /api/index or /api/index/<path>; map them back.
    if scope["type"] in ("http", "websocket"):
        path = scope.get("path", "")
        if path == PREFIX or path.startswith(PREFIX + "/"):
            new = path[len(PREFIX):] or "/"
            scope = {**scope, "path": new, "raw_path": new.encode()}
    await fastapi_app(scope, receive, send)
