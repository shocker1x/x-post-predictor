"""Vercel entry point: exposes the FastAPI app from backend/.

vercel.json rewrites every request to /api/index?__path=<original path>,
so we restore the original path before FastAPI routes it.
"""
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from main import app as fastapi_app  # noqa: E402


async def app(scope, receive, send):
    if scope["type"] in ("http", "websocket"):
        qs = parse_qsl(scope.get("query_string", b"").decode(), keep_blank_values=True)
        orig = next((v for k, v in qs if k == "__path"), None)
        path = scope.get("path", "")
        if orig is not None:
            path = orig if orig.startswith("/") else "/" + orig
        elif path == "/api/index" or path.startswith("/api/index/"):
            path = path[len("/api/index"):] or "/"
        rest = urlencode([(k, v) for k, v in qs if k != "__path"])
        scope = {**scope, "path": path, "raw_path": path.encode(), "query_string": rest.encode()}
    await fastapi_app(scope, receive, send)
