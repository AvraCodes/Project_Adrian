"""
Retention cleanup: delete what we no longer need (M7, ARCHITECTURE §11, CLAUDE.md rule 13).

Big picture: we sell DPDP compliance, so we keep as little as we can. Screenshots can show
people's names (testimonials, team pages), so once a day the worker:
1. deletes whole scans (their pages, findings and screenshots) older than
   RETENTION_SCAN_DAYS (90);
2. deletes the screenshots of scans older than RETENTION_SCREENSHOT_DAYS (30), unless the
   site has a *verified* monitor: its owner asked us to watch it, and the "what changed"
   view shows those screenshots;
3. deletes finished queue jobs (done or failed) older than JOB_KEEP_DAYS; they only hold a
   scan id and an error message;
4. deletes saved AI answers older than RETENTION_SCAN_DAYS. They can quote a site's privacy
   notice, and an old answer is only useful if the exact same text comes back.

Scans that are still queued or running are never touched. Files are deleted before rows:
if the database step then fails, the next run finds the same rows and finishes the job,
whereas the other order could leave files on disk that nothing points at.

Input:  a database session, the media store, the two retention periods
Output: Cleanup (how much was deleted, for the log)
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import ColumnElement, delete, exists, func, select, update
from sqlalchemy.orm import Session

from adrian.db.models import AiCache, Job, JobStatus, Monitor, Page, Scan, ScanStatus
from adrian.storage.media import MediaStore

logger = logging.getLogger("adrian.worker")

# How often the worker loop runs the cleanup, how soon it tries again after a failed run
# (e.g. the database restarted), and how long finished jobs are kept.
CLEANUP_EVERY_SECONDS = 24 * 60 * 60
CLEANUP_RETRY_SECONDS = 60 * 60
JOB_KEEP_DAYS = 7

FINISHED_SCANS = (ScanStatus.DONE, ScanStatus.FAILED)


@dataclass(frozen=True)
class Cleanup:
    scans_deleted: int
    screenshot_scans_cleared: int  # scans whose screenshots were removed
    jobs_deleted: int
    ai_answers_deleted: int


def _older_than(days: int) -> ColumnElement[bool]:
    """SQL condition: the scan was created more than `days` days ago."""
    return Scan.created_at < func.now() - timedelta(days=days)


def _delete_files(media: MediaStore, scan_ids: list[uuid.UUID]) -> list[uuid.UUID]:
    """Delete each scan's media folder; return the scans whose files are really gone.

    One folder we can't delete (e.g. a permissions problem) is logged and skipped, so it
    can't stop the rest of the cleanup. Its rows stay, and the next run tries again.
    """
    cleared = []
    for scan_id in scan_ids:
        try:
            media.delete_prefix(f"scans/{scan_id}")
        except OSError:
            logger.exception("Retention: couldn't delete the files of scan %s", scan_id)
            continue
        cleared.append(scan_id)
    return cleared


def _delete_old_scans(session: Session, media: MediaStore, scan_days: int) -> int:
    """Delete finished scans past the scan retention period, files first."""
    scan_ids = list(
        session.scalars(
            select(Scan.id).where(Scan.status.in_(FINISHED_SCANS), _older_than(scan_days))
        )
    )
    scan_ids = _delete_files(media, scan_ids)
    if scan_ids:
        # Pages and findings go with the scan (ON DELETE CASCADE).
        session.execute(delete(Scan).where(Scan.id.in_(scan_ids)))
        session.commit()
    return len(scan_ids)


def _clear_old_screenshots(session: Session, media: MediaStore, screenshot_days: int) -> int:
    """Remove screenshots of older scans, except for sites with a verified monitor."""
    site_is_monitored = exists().where(
        Monitor.site_id == Scan.site_id, Monitor.verified_at.is_not(None)
    )
    has_screenshots = exists().where(Page.scan_id == Scan.id, Page.screenshot_key.is_not(None))
    scan_ids: list[uuid.UUID] = list(
        session.scalars(
            select(Scan.id).where(
                Scan.status.in_(FINISHED_SCANS),
                _older_than(screenshot_days),
                ~site_is_monitored,
                has_screenshots,
            )
        )
    )
    scan_ids = _delete_files(media, scan_ids)
    if scan_ids:
        # The report then simply shows no screenshot for these pages.
        session.execute(update(Page).where(Page.scan_id.in_(scan_ids)).values(screenshot_key=None))
        session.commit()
    return len(scan_ids)


def _delete_finished_jobs(session: Session) -> int:
    """Delete done or failed jobs older than JOB_KEEP_DAYS."""
    result = session.execute(
        delete(Job).where(
            Job.status.in_((JobStatus.DONE, JobStatus.FAILED)),
            Job.created_at < func.now() - timedelta(days=JOB_KEEP_DAYS),
        )
    )
    session.commit()
    return result.rowcount


def _delete_old_ai_answers(session: Session, days: int) -> int:
    """Delete saved AI answers older than `days` (they would be re-asked if needed)."""
    result = session.execute(
        delete(AiCache).where(AiCache.created_at < func.now() - timedelta(days=days))
    )
    session.commit()
    return result.rowcount


def run_cleanup(
    session: Session, media: MediaStore, screenshot_days: int, scan_days: int
) -> Cleanup:
    """Apply every retention rule once; safe to run again (or on two workers at once)."""
    cleanup = Cleanup(
        scans_deleted=_delete_old_scans(session, media, scan_days),
        screenshot_scans_cleared=_clear_old_screenshots(session, media, screenshot_days),
        jobs_deleted=_delete_finished_jobs(session),
        ai_answers_deleted=_delete_old_ai_answers(session, scan_days),
    )
    logger.info(
        "Retention cleanup: %d scan(s) deleted, screenshots removed from %d scan(s), "
        "%d job(s) and %d saved AI answer(s) deleted",
        cleanup.scans_deleted,
        cleanup.screenshot_scans_cleared,
        cleanup.jobs_deleted,
        cleanup.ai_answers_deleted,
    )
    return cleanup
