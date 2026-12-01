"""
Health endpoint: `GET /api/health`.

Big picture: the web app's home page, Bruno and (later) uptime monitors call this to ask
"is Adrian alive, and can it reach its database?". We answer with a tiny JSON body and an
HTTP status a load balancer understands: 200 when all is well, 503 when Postgres is down.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from adrian.api.schemas import HealthOut
from adrian.db.session import get_session

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["health"])


@router.get(
    "/health",
    response_model=HealthOut,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": HealthOut,
            "description": "The API is running but cannot reach the database.",
        }
    },
)
def get_health(response: Response, session: Annotated[Session, Depends(get_session)]) -> HealthOut:
    """Report whether the API is up and the database answers a trivial query."""
    # `SELECT 1` is the cheapest possible round trip: it proves we can connect and query.
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        # The technical reason goes to the log for us; the caller only learns "unreachable".
        logger.exception("Health check: database is unreachable")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthOut(status="degraded", db="unreachable")
    return HealthOut(status="ok", db="ok")
