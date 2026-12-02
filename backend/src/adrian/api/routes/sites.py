"""
Site endpoints: one scanned website and its scan history.

Big picture: a "site" is the target itself, identified by its canonical origin
(ADR-0014). These read-only endpoints let the web app show a site and its past scans; the
monitor pages in M6 build on them.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from adrian.api.routes.scans import to_scan_out
from adrian.api.schemas import ScanOut, SiteOut
from adrian.db.models import Scan, Site
from adrian.db.session import get_session

router = APIRouter(prefix="/api/sites", tags=["sites"])

DbSession = Annotated[Session, Depends(get_session)]

# Enough history for any screen we plan; older scans are removed by retention anyway.
MAX_SCANS_LISTED = 50


def load_site(session: Session, site_id: uuid.UUID) -> Site:
    """The site row, or a 404 the web app can show."""
    site = session.get(Site, site_id)
    if site is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Site not found.")
    return site


@router.get("/{site_id}", response_model=SiteOut, responses={404: {"description": "No such site."}})
def get_site(site_id: uuid.UUID, session: DbSession) -> SiteOut:
    """One scanned website."""
    site = load_site(session, site_id)
    return SiteOut(id=site.id, origin=site.origin, created_at=site.created_at)


@router.get(
    "/{site_id}/scans",
    response_model=list[ScanOut],
    responses={404: {"description": "No such site."}},
)
def list_site_scans(site_id: uuid.UUID, session: DbSession) -> list[ScanOut]:
    """Every scan of one site, newest first (up to 50)."""
    site = load_site(session, site_id)
    scans = session.scalars(
        select(Scan)
        .where(Scan.site_id == site.id)
        .order_by(Scan.created_at.desc())
        .limit(MAX_SCANS_LISTED)
    )
    return [to_scan_out(scan, site.origin) for scan in scans]
