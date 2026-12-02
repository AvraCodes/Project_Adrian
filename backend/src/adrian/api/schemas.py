"""
API request/response shapes (the contract).

Big picture: these Pydantic models are the single source of truth for what the API sends
and accepts. FastAPI turns them into the OpenAPI schema, and `make types` turns that into
TypeScript types for the web app (ARCHITECTURE §6). Change a shape here, and the frontend
types follow.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthOut(BaseModel):
    """Answer of `GET /api/health`: is the API up, and can it reach the database?"""

    status: Literal["ok", "degraded"]
    db: Literal["ok", "unreachable"]


# --- Scans and sites ------------------------------------------------------------------------
# The enumerated fields are Literals (not plain strings) so the generated TypeScript types
# are exact, e.g. status: "queued" | "running" | "done" | "failed".

ScanStatusValue = Literal["queued", "running", "done", "failed"]
ScanTriggerValue = Literal["manual", "scheduled"]


class ScanCreate(BaseModel):
    """Body of `POST /api/scans`: the address a visitor typed, as typed."""

    url: str = Field(min_length=1, max_length=2048, examples=["example.com"])


class ScanOut(BaseModel):
    """One scan: where it stands (status, progress) and, once done, its score."""

    id: uuid.UUID
    site_id: uuid.UUID
    origin: str
    status: ScanStatusValue
    trigger: ScanTriggerValue
    ruleset_version: str
    pages_found: int
    pages_scanned: int
    score: int | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    # True when POST /api/scans handed back an existing scan (recent or already running)
    # instead of starting a new one.
    reused: bool = False


class SiteOut(BaseModel):
    """A scanned website, identified by its canonical origin."""

    id: uuid.UUID
    origin: str
    created_at: datetime
