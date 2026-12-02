"""
API request/response shapes (the contract).

Big picture: these Pydantic models are the single source of truth for what the API sends
and accepts. FastAPI turns them into the OpenAPI schema, and `make types` turns that into
TypeScript types for the web app (ARCHITECTURE §6). Change a shape here, and the frontend
types follow.
"""

from typing import Literal

from pydantic import BaseModel


class HealthOut(BaseModel):
    """Answer of `GET /api/health`: is the API up, and can it reach the database?"""

    status: Literal["ok", "degraded"]
    db: Literal["ok", "unreachable"]
