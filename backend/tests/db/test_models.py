"""
Tests for the database tables and their constraints.

Big picture: the partial unique index `uq_scans_one_active_per_site` is what makes "only one
queued or running scan per site" safe even when two requests arrive at once. Here we prove
Postgres itself enforces it, and that it stops applying once the first scan is finished.
"""

from collections.abc import Callable

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from adrian.db.models import Scan, ScanStatus


def _second_scan(session: Session, first: Scan, status: ScanStatus) -> None:
    """Insert another scan of the same site as `first` and commit."""
    session.add(Scan(site_id=first.site_id, status=status, ruleset_version="test", region="local"))
    session.commit()


@pytest.mark.parametrize("second_status", [ScanStatus.QUEUED, ScanStatus.RUNNING])
@pytest.mark.parametrize("first_status", [ScanStatus.QUEUED, ScanStatus.RUNNING])
def test_second_active_scan_for_same_site_is_rejected(
    session: Session,
    make_scan: Callable[..., Scan],
    first_status: ScanStatus,
    second_status: ScanStatus,
) -> None:
    first = make_scan(status=first_status)

    with pytest.raises(IntegrityError, match="uq_scans_one_active_per_site"):
        _second_scan(session, first, second_status)


@pytest.mark.parametrize("finished_status", [ScanStatus.DONE, ScanStatus.FAILED])
def test_new_scan_allowed_once_the_previous_one_finished(
    session: Session, make_scan: Callable[..., Scan], finished_status: ScanStatus
) -> None:
    first = make_scan(status=ScanStatus.RUNNING)
    first.status = finished_status
    session.commit()

    _second_scan(session, first, ScanStatus.QUEUED)

    active = session.query(Scan).filter(Scan.site_id == first.site_id).count()
    assert active == 2


def test_status_outside_allowed_values_is_rejected(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    # The CHECK constraint guards the column even if someone writes raw SQL.
    scan = make_scan()
    with pytest.raises(IntegrityError, match='"ck_scans_scan_status"'):
        session.execute(Scan.__table__.update().where(Scan.id == scan.id).values(status="paused"))
