"""Render entry point. Normal local launches still use backend.main."""
import base64
import os
from secrets import compare_digest

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .main import app
from .emergency_api import local
from .video import ROOT

password = os.environ.get("PORTAL_PASSWORD", "")
if len(password) < 16:
    raise RuntimeError("Configure a private PORTAL_PASSWORD of at least 16 characters")
expected = b"Basic " + base64.b64encode(("operator:" + password).encode())


def hosted_operator(request: Request):
    # The outer middleware authenticates the operator before routing.
    if request.method != "GET" and request.headers.get("x-curve-demo") != "local-operator":
        raise HTTPException(403, "Use the demonstration controls")


app.dependency_overrides[local] = hosted_operator


@app.middleware("http")
async def gate(request: Request, call_next):
    path = request.url.path
    if path == "/api/health" and request.method == "GET":
        return await call_next(request)
    if not compare_digest(request.headers.get("authorization", "").encode(), expected):
        return JSONResponse({"detail": "Sign in required"}, 401,
                            headers={"WWW-Authenticate": 'Basic realm="CurveGuard"'})
    if request.method not in {"GET", "HEAD"}:
        hosted = request.headers.get("x-curve-demo") == "local-operator"
        if not hosted or request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Use the portal"}, 403)
    if path.startswith(("/api/voice/", "/api/videos/upload", "/api/analysis/", "/api/media/")):
        return JSONResponse({"detail": "Available only on the local installation"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


app.mount("/", StaticFiles(directory=ROOT / "frontend" / "dist", html=True), name="portal")
