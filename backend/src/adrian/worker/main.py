"""
The worker process: `python -m adrian.worker.main` (started by `make dev-worker`).

Big picture: the API only puts scan jobs in the queue; this loop does the work. Every
couple of seconds it:
  0. every 10 minutes, queues re-scans of verified monitors that are due (scheduler.py),
     and once a day deletes data past its retention period (retention.py);
  1. takes back jobs from workers that died (expired leases) and closes scans whose job
     has run out of retries,
  2. claims the oldest due job,
  3. runs the scan pipeline for it, then marks the job done, or failed (retried later).

A heartbeat each round lets a watchdog restart the worker if the loop ever hangs.

Stopping: Ctrl-C (SIGINT) or SIGTERM asks the loop to stop. A scan that is already running
is finished first, so we never leave a half-done job behind on a normal shutdown.

Each step uses its own short database session, so one step's error can't leave a broken
session for the next.
"""

import logging
import signal
import threading
import time
import uuid
from types import FrameType

from sqlalchemy.orm import Session, sessionmaker

from adrian.config import get_settings
from adrian.db.models import Job
from adrian.db.session import get_session_factory
from adrian.logs import log_fields, setup_logging
from adrian.scanner.verify import verify_site
from adrian.storage.media import LocalMediaStore
from adrian.worker import pipeline, queue, retention, scheduler
from adrian.worker.heartbeat import Heartbeat

logger = logging.getLogger("adrian.worker")

# Pause between loop rounds when the queue is empty.
POLL_SECONDS = 2.0

# Cap on how much of an exception message we store in jobs.last_error.
MAX_ERROR_CHARS = 2000


def run_once(session_factory: sessionmaker[Session]) -> bool:
    """One round of the loop. Returns True if a job was processed, False if none was due."""
    # Housekeeping first, so jobs of crashed workers become claimable in this same round.
    with session_factory() as session:
        reaped = queue.reap_expired_leases(session)
        closed = pipeline.fail_scans_whose_job_gave_up(session)
    if reaped or closed:
        logger.warning("Reaped %d expired job lease(s); closed %d dead scan(s)", reaped, closed)

    with session_factory() as session:
        job = queue.claim_next(session)
    if job is None:
        return False

    process_job(session_factory, job)
    return True


def process_job(session_factory: sessionmaker[Session], job: Job) -> None:
    """Run the scan a job points at, then record success or failure on the job."""
    scan_id = uuid.UUID(job.payload["scan_id"])
    # Every log line written while we handle this job carries its job and scan ids.
    with log_fields(job_id=job.id, scan_id=scan_id):
        _process_job(session_factory, job, scan_id)


def _process_job(session_factory: sessionmaker[Session], job: Job, scan_id: uuid.UUID) -> None:
    logger.info("Job %s: starting scan %s (attempt %d)", job.id, scan_id, job.attempts)

    # Lease renewals get their own session so they commit independently of the pipeline.
    # Each renewal also proves we still own the job (lease fencing): if the lease was lost,
    # it raises LeaseLostError and the scan stops.
    def renew_lease() -> None:
        with session_factory() as lease_session:
            queue.renew_lease(lease_session, job.id, job.attempts)

    try:
        with session_factory() as session:
            pipeline.run_scan(session, scan_id, renew_lease)
        with session_factory() as session:
            queue.complete(session, job.id, job.attempts)
        logger.info("Job %s: scan %s done", job.id, scan_id)
    except queue.LeaseLostError:
        # We were too slow and the job was handed to another worker, which now owns the scan.
        # Leave both alone: no retry bookkeeping, no "failed" message for the user.
        logger.warning("Job %s: lease lost, leaving scan %s to its new worker", job.id, scan_id)
    except Exception as error:
        # The full traceback goes to the log; the job keeps a short version for inspection.
        logger.exception("Job %s: scan %s raised an error", job.id, scan_id)
        with session_factory() as session:
            try:
                will_retry = queue.fail(
                    session, job.id, job.attempts, repr(error)[:MAX_ERROR_CHARS]
                )
            except queue.LeaseLostError:
                logger.warning("Job %s: lease lost while failing; another worker owns it", job.id)
                return
        if will_retry:
            logger.info("Job %s: scan %s will be retried", job.id, scan_id)
        else:
            # No attempts left: tell the user, in plain words, that the scan failed.
            with session_factory() as session:
                pipeline.mark_scan_failed(session, scan_id, pipeline.SCAN_FAILED_MESSAGE)
            logger.error("Job %s: scan %s failed for good", job.id, scan_id)


def run_scheduler(session_factory: sessionmaker[Session]) -> None:
    """Queue re-scans of verified monitors that are due (see worker/scheduler.py)."""
    settings = get_settings()
    with session_factory() as session:
        scheduler.enqueue_due_rescans(
            session, settings.ruleset_version, settings.scan_region, still_owned=_still_owned
        )


def _still_owned(origin: str, token: str) -> bool:
    """The owner's meta tag or DNS record is still in place (scanner/verify.py)."""
    settings = get_settings()
    result = verify_site(
        origin,
        token,
        allow_private=settings.allow_private_targets,
        user_agent=settings.scan_user_agent,
    )
    return result.method is not None


def run_cleanup(session_factory: sessionmaker[Session]) -> None:
    """Delete scans, screenshots and jobs past their retention period (worker/retention.py)."""
    settings = get_settings()
    with session_factory() as session:
        retention.run_cleanup(
            session,
            LocalMediaStore(settings.media_dir),
            screenshot_days=settings.retention_screenshot_days,
            scan_days=settings.retention_scan_days,
        )


def run_forever(
    session_factory: sessionmaker[Session],
    stop: threading.Event,
    heartbeat: Heartbeat | None = None,
) -> None:
    """Keep running rounds until `stop` is set. Unexpected loop errors are logged, not fatal.

    Each round starts with a heartbeat, so a loop that hangs is noticed (worker/heartbeat.py).
    """
    # The scheduler and the cleanup run at start-up, then every SCHEDULE_EVERY_SECONDS and
    # CLEANUP_EVERY_SECONDS. Each is safe to run on several workers at once.
    next_schedule = next_cleanup = time.monotonic()
    while not stop.is_set():
        if heartbeat is not None:
            heartbeat.beat()
        try:
            if time.monotonic() >= next_schedule:
                next_schedule = time.monotonic() + scheduler.SCHEDULE_EVERY_SECONDS
                run_scheduler(session_factory)
            if time.monotonic() >= next_cleanup:
                # If this run fails, try again in an hour rather than a day; once it
                # succeeds, the next run is a day away.
                next_cleanup = time.monotonic() + retention.CLEANUP_RETRY_SECONDS
                run_cleanup(session_factory)
                next_cleanup = time.monotonic() + retention.CLEANUP_EVERY_SECONDS
            processed = run_once(session_factory)
        except Exception:
            # E.g. the database restarted. Log it and try again after the usual pause.
            logger.exception("Worker loop error; retrying in %.0f s", POLL_SECONDS)
            processed = False
        # After a job, look for the next one at once; when idle, wait (but wake on stop).
        if not processed:
            stop.wait(POLL_SECONDS)


def main() -> None:
    """Entry point: set up logging and signal handling, then run the loop."""
    setup_logging(get_settings().log_format)
    stop = threading.Event()

    # SIGINT / SIGTERM only set the stop flag; the current job finishes before we exit.
    def request_stop(signal_number: int, _frame: FrameType | None) -> None:
        logger.info(
            "Got %s: finishing the current job, then stopping", signal.Signals(signal_number).name
        )
        stop.set()

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)

    # A watchdog restarts the worker if the loop stops making progress (worker/heartbeat.py).
    heartbeat = Heartbeat()
    heartbeat.beat()
    heartbeat.start_watchdog(stop)

    logger.info("Worker started; polling the job queue every %.0f s", POLL_SECONDS)
    run_forever(get_session_factory(), stop, heartbeat)
    logger.info("Worker stopped")


if __name__ == "__main__":
    main()
