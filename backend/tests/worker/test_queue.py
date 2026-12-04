"""
Tests for the Postgres job queue (worker/queue.py).

Big picture: the queue must hand each job to exactly one worker, rescue jobs from workers
that died, retry failures with growing pauses, and never start a job before it is due.
These tests use real Postgres connections (several at once where concurrency matters).
"""

import threading
from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from adrian.db.models import Job, JobKind, JobStatus
from adrian.worker import queue


def _db_now(session: Session) -> datetime:
    """The database clock, which is what the queue uses for every time decision."""
    return session.execute(select(func.now())).scalar_one()


def _reload(session: Session, job_id: int) -> Job:
    """Fresh copy of a job straight from the database."""
    session.expire_all()
    return session.get_one(Job, job_id)


def test_two_workers_never_claim_the_same_job(session_factory: sessionmaker[Session]) -> None:
    # Fifty jobs, two worker threads with their own connections, claiming as fast as they can.
    with session_factory() as session:
        job_ids = {queue.enqueue(session, JobKind.SCAN, {"n": n}).id for n in range(50)}

    claimed: dict[str, list[int]] = {"a": [], "b": []}
    start_together = threading.Barrier(2)

    def worker(name: str) -> None:
        with session_factory() as session:
            start_together.wait()
            while (job := queue.claim_next(session)) is not None:
                claimed[name].append(job.id)

    threads = [threading.Thread(target=worker, args=(name,)) for name in claimed]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    # Every job was claimed exactly once, across both workers.
    all_claims = claimed["a"] + claimed["b"]
    assert sorted(all_claims) == sorted(job_ids)
    assert len(all_claims) == len(set(all_claims))


def test_claim_sets_running_attempt_and_lease(session: Session) -> None:
    queue.enqueue(session, JobKind.SCAN, {"scan_id": "x"})

    job = queue.claim_next(session, lease_seconds=600)

    assert job is not None
    assert job.status == JobStatus.RUNNING
    assert job.attempts == 1
    assert job.lease_expires_at is not None
    seconds_left = (job.lease_expires_at - _db_now(session)).total_seconds()
    assert 590 <= seconds_left <= 600
    # Nothing else is due, so the next claim finds nothing.
    assert queue.claim_next(session) is None


def test_claim_ignores_jobs_not_yet_due(session: Session) -> None:
    later = queue.enqueue(session, JobKind.SCAN, {"n": 1}, run_after=timedelta(minutes=5))

    assert queue.claim_next(session) is None

    # Once its time has come, the same job is claimable.
    session.execute(update(Job).where(Job.id == later.id).values(run_after=func.now()))
    session.commit()
    claimed = queue.claim_next(session)
    assert claimed is not None and claimed.id == later.id


def test_claim_takes_oldest_due_job_first(session: Session) -> None:
    first = queue.enqueue(session, JobKind.SCAN, {"n": 1})
    queue.enqueue(session, JobKind.SCAN, {"n": 2})

    claimed = queue.claim_next(session)
    assert claimed is not None and claimed.id == first.id


def test_a_person_waiting_goes_ahead_of_older_background_jobs(session: Session) -> None:
    queue.enqueue(session, JobKind.SCAN, {"n": 1}, priority=queue.PRIORITY_BACKGROUND)
    person = queue.enqueue(session, JobKind.SCAN, {"n": 2})

    claimed = queue.claim_next(session)
    assert claimed is not None and claimed.id == person.id


def test_expired_lease_is_requeued(session: Session) -> None:
    queue.enqueue(session, JobKind.SCAN, {"n": 1})
    job = queue.claim_next(session)
    assert job is not None

    # A lease that ended a second ago: the worker "died" without finishing.
    queue.renew_lease(session, job.id, job.attempts, lease_seconds=-1)
    assert queue.reap_expired_leases(session) == 1

    reaped = _reload(session, job.id)
    assert reaped.status == JobStatus.QUEUED
    assert reaped.lease_expires_at is None
    assert reaped.last_error == queue.LEASE_EXPIRED_ERROR
    # And another worker can pick it up again right away.
    again = queue.claim_next(session)
    assert again is not None and again.id == job.id and again.attempts == 2


def test_live_lease_is_left_alone(session: Session) -> None:
    queue.enqueue(session, JobKind.SCAN, {"n": 1})
    job = queue.claim_next(session)
    assert job is not None

    assert queue.reap_expired_leases(session) == 0
    assert _reload(session, job.id).status == JobStatus.RUNNING


def test_expired_lease_on_last_attempt_becomes_failed(session: Session) -> None:
    queue.enqueue(session, JobKind.SCAN, {"n": 1})
    job = queue.claim_next(session)
    assert job is not None
    # Pretend this was already the final allowed attempt.
    session.execute(update(Job).where(Job.id == job.id).values(attempts=Job.max_attempts))
    session.commit()

    queue.renew_lease(session, job.id, job.attempts, lease_seconds=-1)
    assert queue.reap_expired_leases(session) == 1

    reaped = _reload(session, job.id)
    assert reaped.status == JobStatus.FAILED
    assert reaped.last_error == queue.LEASE_EXPIRED_ERROR


def _seconds_until_due(session: Session, job_id: int) -> float:
    return (_reload(session, job_id).run_after - _db_now(session)).total_seconds()


def _claim_attempt(session: Session) -> int:
    """Claim the next job and return the attempt number this claim holds."""
    claimed = queue.claim_next(session)
    assert claimed is not None
    return claimed.attempts


def test_fail_backs_off_30s_then_120s_then_gives_up(session: Session) -> None:
    job = queue.enqueue(session, JobKind.SCAN, {"n": 1})

    # Attempt 1 fails: retry in about 30 seconds.
    attempt = _claim_attempt(session)
    assert queue.fail(session, job.id, attempt, "boom 1") is True
    assert _reload(session, job.id).status == JobStatus.QUEUED
    assert 28 <= _seconds_until_due(session, job.id) <= 30

    # Attempt 2 fails: retry in about 2 minutes. (We make it due now to claim it.)
    session.execute(update(Job).where(Job.id == job.id).values(run_after=func.now()))
    session.commit()
    attempt = _claim_attempt(session)
    assert queue.fail(session, job.id, attempt, "boom 2") is True
    assert 118 <= _seconds_until_due(session, job.id) <= 120

    # Attempt 3 fails: no attempts left, the job is failed for good.
    session.execute(update(Job).where(Job.id == job.id).values(run_after=func.now()))
    session.commit()
    attempt = _claim_attempt(session)
    assert queue.fail(session, job.id, attempt, "boom 3") is False

    final = _reload(session, job.id)
    assert final.status == JobStatus.FAILED
    assert final.attempts == 3
    assert final.last_error == "boom 3"
    assert queue.claim_next(session) is None


def test_complete_marks_done_and_releases_lease(session: Session) -> None:
    queue.enqueue(session, JobKind.SCAN, {"n": 1})
    job = queue.claim_next(session)
    assert job is not None

    queue.complete(session, job.id, job.attempts)

    done = _reload(session, job.id)
    assert done.status == JobStatus.DONE
    assert done.lease_expires_at is None


# --- lease fencing (Q9): a worker that lost its lease can't touch the job any more -------


def _lose_lease_to_another_worker(session: Session) -> tuple[Job, int]:
    """Worker A claims a job, its lease runs out, the reaper requeues it, worker B claims it.

    Returns the job and worker A's (now stale) attempt number.
    """
    queue.enqueue(session, JobKind.SCAN, {"n": 1})
    job = queue.claim_next(session)
    assert job is not None
    stale_attempt = job.attempts
    queue.renew_lease(session, job.id, stale_attempt, lease_seconds=-1)
    assert queue.reap_expired_leases(session) == 1
    reclaimed = queue.claim_next(session)
    assert reclaimed is not None and reclaimed.attempts == stale_attempt + 1
    return reclaimed, stale_attempt


def test_stale_worker_cannot_renew(session: Session) -> None:
    job, stale_attempt = _lose_lease_to_another_worker(session)
    lease_before = _reload(session, job.id).lease_expires_at

    with pytest.raises(queue.LeaseLostError):
        queue.renew_lease(session, job.id, stale_attempt, lease_seconds=3600)

    assert _reload(session, job.id).lease_expires_at == lease_before


def test_stale_worker_cannot_complete(session: Session) -> None:
    job, stale_attempt = _lose_lease_to_another_worker(session)

    with pytest.raises(queue.LeaseLostError):
        queue.complete(session, job.id, stale_attempt)

    assert _reload(session, job.id).status == JobStatus.RUNNING  # still the new worker's


def test_stale_worker_cannot_fail(session: Session) -> None:
    job, stale_attempt = _lose_lease_to_another_worker(session)

    with pytest.raises(queue.LeaseLostError):
        queue.fail(session, job.id, stale_attempt, "late error")

    reloaded = _reload(session, job.id)
    assert reloaded.status == JobStatus.RUNNING
    assert reloaded.last_error == queue.LEASE_EXPIRED_ERROR  # not overwritten


def test_current_worker_can_still_finish(session: Session) -> None:
    job, _ = _lose_lease_to_another_worker(session)

    queue.complete(session, job.id, job.attempts)

    assert _reload(session, job.id).status == JobStatus.DONE


def test_completed_job_cannot_be_failed_afterwards(session: Session) -> None:
    queue.enqueue(session, JobKind.SCAN, {"n": 1})
    job = queue.claim_next(session)
    assert job is not None
    attempt = job.attempts
    queue.complete(session, job.id, attempt)

    with pytest.raises(queue.LeaseLostError):
        queue.fail(session, job.id, attempt, "too late")
