"""
The job queue: a Postgres table that hands background work to workers (ADR-0003).

Big picture: the API calls `enqueue` to add a scan job. Each worker loop calls
`reap_expired_leases` (to rescue jobs from crashed workers), then `claim_next` to take the
oldest job that is due. While working, the worker calls `renew_lease` so nobody thinks it
died; at the end it calls `complete`, or `fail` if something went wrong (which retries with
a growing delay until the job runs out of attempts).

How "two workers never take the same job" works: `claim_next` locks the row it picks with
`FOR UPDATE SKIP LOCKED`, so a second worker looking at the same moment skips that row and
takes the next one instead.

Lease fencing (Q9): a worker that froze past its lease may wake up after the reaper has handed
its job to someone else. So `renew_lease`, `complete` and `fail` take the attempt number the
worker claimed (`job.attempts`, which every claim increases by one) and only act while the
job is still running under that same attempt. Otherwise they raise `LeaseLostError`, and the
late worker stops without touching the job.

All time comparisons use the database clock (`now()`), never Python's, so several worker
machines with slightly different clocks still agree on what is "due" or "expired".

Every function commits its own change, so callers should pass a session that has no other
pending work.
"""

from datetime import timedelta
from typing import Any

from sqlalchemy import ColumnElement, func, select, update
from sqlalchemy.orm import Session

from adrian.db.models import Job, JobKind, JobStatus

# How long a claimed job stays reserved for its worker before others may take it back.
DEFAULT_LEASE_SECONDS = 600

# Wait before retry number N (after failed attempt N). Later attempts reuse the last value.
RETRY_BACKOFF_SECONDS = {1: 30, 2: 120}

# Job priorities: lower numbers are claimed first. A person who pressed "Scan" is waiting;
# scheduled re-scans are not.
PRIORITY_PERSON_WAITING = 0
PRIORITY_BACKGROUND = 1

# Recorded on jobs taken back from a worker that stopped renewing its lease.
LEASE_EXPIRED_ERROR = "worker stopped responding"


class LeaseLostError(RuntimeError):
    """This worker no longer owns the job: its lease expired and the job moved on."""


def _seconds(seconds: int) -> timedelta:
    """A duration Postgres can add to `now()` (sent as an interval)."""
    return timedelta(seconds=seconds)


def enqueue(
    session: Session,
    kind: JobKind,
    payload: dict[str, Any],
    run_after: timedelta | None = None,
    priority: int = PRIORITY_PERSON_WAITING,
) -> Job:
    """Add a job to the queue and commit. `run_after` delays it by that much from now."""
    job = Job(kind=kind, payload=payload, priority=priority)
    # No delay means "due right away": the column's default is the database's now().
    if run_after is not None:
        job.run_after = func.now() + run_after
    session.add(job)
    session.commit()
    return job


def promote_scan_job(session: Session, scan_id: str) -> None:
    """A person is now waiting for this scan's queued job: move it to the front, and commit.

    Used when someone asks for a scan and gets back a scheduled re-scan that is still
    queued; it must not wait behind other people's scans as background work.
    """
    session.execute(
        update(Job)
        .where(
            Job.status == JobStatus.QUEUED,
            Job.payload["scan_id"].astext == scan_id,
            Job.priority != PRIORITY_PERSON_WAITING,
        )
        .values(priority=PRIORITY_PERSON_WAITING)
    )
    session.commit()


def claim_next(session: Session, lease_seconds: int = DEFAULT_LEASE_SECONDS) -> Job | None:
    """Take the most urgent due job, mark it running under a lease, commit; None if none."""
    # Pick one due job and lock it; SKIP LOCKED makes other workers pass over it instead of
    # waiting, so each job goes to exactly one worker. A job a person is waiting for goes
    # ahead of background work; within the same priority, the oldest goes first.
    next_due_job = (
        select(Job.id)
        .where(Job.status == JobStatus.QUEUED, Job.run_after <= func.now())
        .order_by(Job.priority, Job.run_after, Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
        .scalar_subquery()
    )
    # In the same statement, flip it to running, count the attempt and start the lease.
    claim = (
        update(Job)
        .where(Job.id == next_due_job)
        .values(
            status=JobStatus.RUNNING,
            attempts=Job.attempts + 1,
            lease_expires_at=func.now() + _seconds(lease_seconds),
        )
        .returning(Job)
        .execution_options(synchronize_session=False, populate_existing=True)
    )
    job = session.execute(claim).scalar_one_or_none()
    session.commit()
    return job


def _still_ours(job_id: int, attempt: int) -> ColumnElement[bool]:
    """Condition: the job is running under the lease this worker claimed (attempt number)."""
    return (Job.id == job_id) & (Job.status == JobStatus.RUNNING) & (Job.attempts == attempt)


def _update_own_job(session: Session, job_id: int, attempt: int, **values: Any) -> None:
    """Update the job only if this worker still holds its lease; else LeaseLostError."""
    result = session.execute(update(Job).where(_still_ours(job_id, attempt)).values(**values))
    if result.rowcount != 1:
        session.rollback()
        raise LeaseLostError(f"job {job_id} attempt {attempt} is no longer ours")
    session.commit()


def renew_lease(
    session: Session, job_id: int, attempt: int, lease_seconds: int = DEFAULT_LEASE_SECONDS
) -> None:
    """Push the lease end further out: "I'm still working on this job"."""
    _update_own_job(session, job_id, attempt, lease_expires_at=func.now() + _seconds(lease_seconds))


def complete(session: Session, job_id: int, attempt: int) -> None:
    """Mark a job finished successfully and release its lease."""
    _update_own_job(session, job_id, attempt, status=JobStatus.DONE, lease_expires_at=None)


def fail(session: Session, job_id: int, attempt: int, error: str) -> bool:
    """Record a failed attempt. Returns True if the job will be retried, False if it gave up."""
    # Lock the row while we decide, so a reaper running at the same moment can't interfere.
    job = session.execute(
        select(Job).where(_still_ours(job_id, attempt)).with_for_update()
    ).scalar_one_or_none()
    if job is None:
        session.rollback()
        raise LeaseLostError(f"job {job_id} attempt {attempt} is no longer ours")

    # Attempts left: put it back in the queue, due after a growing pause.
    will_retry = job.attempts < job.max_attempts
    if will_retry:
        backoff = RETRY_BACKOFF_SECONDS.get(job.attempts, max(RETRY_BACKOFF_SECONDS.values()))
        job.status = JobStatus.QUEUED
        job.run_after = func.now() + _seconds(backoff)
    else:
        job.status = JobStatus.FAILED

    job.lease_expires_at = None
    job.last_error = error
    session.commit()
    return will_retry


def reap_expired_leases(session: Session) -> int:
    """Take back running jobs whose lease ran out. Returns how many jobs were touched."""
    lease_expired = (Job.status == JobStatus.RUNNING) & (Job.lease_expires_at < func.now())

    # Jobs with attempts left go back to the queue, due right away.
    requeued = session.execute(
        update(Job)
        .where(lease_expired, Job.attempts < Job.max_attempts)
        .values(
            status=JobStatus.QUEUED,
            run_after=func.now(),
            lease_expires_at=None,
            last_error=LEASE_EXPIRED_ERROR,
        )
    )
    # Jobs that already used every attempt are given up for good.
    given_up = session.execute(
        update(Job)
        .where(lease_expired, Job.attempts >= Job.max_attempts)
        .values(status=JobStatus.FAILED, lease_expires_at=None, last_error=LEASE_EXPIRED_ERROR)
    )
    session.commit()
    return requeued.rowcount + given_up.rowcount
