"""
FastAPI application: the entry point of the API pillar.

Big picture: uvicorn loads `app` from here (`make dev-api`). We create the app, allow the
web app's origin through CORS so the browser may call us, and plug in one router per area
of the API: health, scans and sites (monitors join in M6).
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from adrian.api.routes import checks, health, media, monitors, reports, scans, sites
from adrian.config import get_settings

app = FastAPI(title="Adrian API", version="0.1.0")

# Browsers block cross-site calls unless we say otherwise. Only the web app's own address
# (WEB_ORIGIN) is allowed, and only the methods the API actually uses.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[get_settings().web_origin],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(health.router)
app.include_router(scans.router)
app.include_router(reports.router)
app.include_router(checks.router)
app.include_router(monitors.router)
app.include_router(sites.router)
app.include_router(media.router)
