"""
Retention cleanup (worker/retention.py).

Big picture: old scans disappear with their files; old screenshots disappear unless the
site has a verified monitor; running scans and recent data are never touched; old finished
jobs go too. Everything runs against the real test database and a real media folder.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from adrian.db.models import (
    AiCache,
    Finding,
    Job,
    JobKind,
    JobStatus,
    Monitor,
    Page,
    Scan,
    ScanStatus,
)
from adrian.storage.media import LocalMediaStore
from adrian.worker.retention import Cleanup, run_cleanup


def age(session: Session, scan: Scan, days: int) -> None:
    session.execute(
        update(Scan).where(Scan.id == scan.id).values(created_at=func.now() - timedelta(days=days))
    )
    session.commit()


def with_screenshot(session: Session, media: LocalMediaStore, scan: Scan) -> str:
    """Give the scan one page with a saved screenshot; return its media key."""
    key = f"scans/{scan.id}/0.png"
    media.put(key, b"png", "image/png")
    session.add(Page(scan_id=scan.id, url="https://x.in/", screenshot_key=key))
    session.commit()
    return key


def cleanup(session: Session, media: LocalMediaStore) -> Cleanup:
    return run_cleanup(session, media, screenshot_days=30, scan_days=90)


def test_scans_past_ninety_days_are_deleted_with_their_files(
    session: Session, make_scan: Callable[..., Scan], tmp_path: Path
) -> None:
    media = LocalMediaStore(tmp_path)
    old = make_scan(status=ScanStatus.DONE)
    key = with_screenshot(session, media, old)
    session.add(
        Finding(
            scan_id=old.id,
            check_id="C01",
            result="fail",
            severity="high",
            title="t",
            summary="s",
            fix="f",
            fingerprint="fp",
        )
    )
    session.commit()
    age(session, old, days=91)
    recent = make_scan(status=ScanStatus.DONE)

    result = cleanup(session, media)

    assert result.scans_deleted == 1
    assert session.scalars(select(Scan.id)).all() == [recent.id]
    assert session.scalar(select(func.count()).select_from(Page)) == 0
    assert session.scalar(select(func.count()).select_from(Finding)) == 0
    assert not media.path_for(key).exists()


def test_old_screenshots_go_but_the_scan_stays(
    session: Session, make_scan: Callable[..., Scan], tmp_path: Path
) -> None:
    media = LocalMediaStore(tmp_path)
    scan = make_scan(status=ScanStatus.DONE)
    key = with_screenshot(session, media, scan)
    age(session, scan, days=31)

    result = cleanup(session, media)

    assert result.screenshot_scans_cleared == 1 and result.scans_deleted == 0
    page = session.scalars(select(Page)).one()
    session.refresh(page)
    assert page.screenshot_key is None
    assert not media.path_for(key).exists()
    assert cleanup(session, media).screenshot_scans_cleared == 0  # nothing left to do


def test_a_verified_monitor_keeps_its_screenshots_an_unverified_one_does_not(
    session: Session, make_scan: Callable[..., Scan], tmp_path: Path
) -> None:
    media = LocalMediaStore(tmp_path)
    watched, unverified = make_scan(status=ScanStatus.DONE), make_scan(status=ScanStatus.DONE)
    watched_key = with_screenshot(session, media, watched)
    unverified_key = with_screenshot(session, media, unverified)
    session.add_all(
        [
            Monitor(site_id=watched.site_id, verification_token="a", verified_at=datetime.now(UTC)),
            Monitor(site_id=unverified.site_id, verification_token="b"),
        ]
    )
    session.commit()
    age(session, watched, days=45)
    age(session, unverified, days=45)

    cleanup(session, media)

    assert media.path_for(watched_key).exists()
    assert not media.path_for(unverified_key).exists()


def test_running_and_recent_scans_are_never_touched(
    session: Session, make_scan: Callable[..., Scan], tmp_path: Path
) -> None:
    media = LocalMediaStore(tmp_path)
    running = make_scan(status=ScanStatus.RUNNING)
    running_key = with_screenshot(session, media, running)
    age(session, running, days=200)  # e.g. stuck in a retry backoff
    recent = make_scan(status=ScanStatus.DONE)
    recent_key = with_screenshot(session, media, recent)

    result = cleanup(session, media)

    assert result.scans_deleted == 0 and result.screenshot_scans_cleared == 0
    assert media.path_for(running_key).exists() and media.path_for(recent_key).exists()


def test_old_finished_jobs_are_deleted_queued_ones_stay(session: Session, tmp_path: Path) -> None:
    old = func.now() - timedelta(days=8)
    session.add_all(
        [
            Job(kind=JobKind.SCAN, status=JobStatus.DONE, created_at=old),
            Job(kind=JobKind.SCAN, status=JobStatus.FAILED, created_at=old),
            Job(kind=JobKind.SCAN, status=JobStatus.QUEUED, created_at=old),
            Job(kind=JobKind.SCAN, status=JobStatus.DONE),
        ]
    )
    session.commit()

    assert cleanup(session, LocalMediaStore(tmp_path)).jobs_deleted == 2
    assert session.scalar(select(func.count()).select_from(Job)) == 2


def test_saved_ai_answers_past_ninety_days_are_deleted(session: Session, tmp_path: Path) -> None:
    session.add_all(
        [
            AiCache(key="old", result={}, created_at=func.now() - timedelta(days=91)),
            AiCache(key="recent", result={}),
        ]
    )
    session.commit()

    assert cleanup(session, LocalMediaStore(tmp_path)).ai_answers_deleted == 1
    assert session.scalars(select(AiCache.key)).all() == ["recent"]


def test_one_undeletable_folder_does_not_stop_the_cleanup(
    session: Session, make_scan: Callable[..., Scan], tmp_path: Path
) -> None:
    media = LocalMediaStore(tmp_path)
    stuck, fine = make_scan(status=ScanStatus.DONE), make_scan(status=ScanStatus.DONE)
    with_screenshot(session, media, stuck)
    with_screenshot(session, media, fine)
    age(session, stuck, days=91)
    age(session, fine, days=91)
    real_delete = media.delete_prefix

    def delete_prefix(prefix: str) -> None:
        if str(stuck.id) in prefix:
            raise PermissionError("read-only folder")
        real_delete(prefix)

    media.delete_prefix = delete_prefix  # type: ignore[method-assign]

    assert cleanup(session, media).scans_deleted == 1
    assert session.scalars(select(Scan.id)).all() == [stuck.id]  # kept for the next run
