"""
Tests for the worker loop (worker/main.py).

Big picture: one loop round should take a queued scan job, run the pipeline and leave the
scan `done` and the job `done`. When the pipeline keeps crashing, the job is retried and,
on the last attempt, the scan is failed with a plain-language message.
"""

from collections.abc import Callable
from datetime import timedelta

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from adrian.db.models import Job, JobKind, JobStatus, Page, Scan, ScanStatus
from adrian.scanner.crawler import CrawlPlan
from adrian.scanner.evidence import PageEvidence, SiteEvidence
from adrian.scanner.page_capture import CaptureResult
from adrian.worker import main, pipeline, queue


def capture_nothing(
    origin: str, _urls: object, *, pages_found: int, **_kwargs: object
) -> CaptureResult:
    """A capture that visits no pages (no browser needed)."""
    return CaptureResult(SiteEvidence(origin=origin, pages_found=pages_found), False)


@pytest.fixture(autouse=True)
def no_stub_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the worker loop test offline; browser behavior has dedicated integration tests."""
    monkeypatch.setattr(pipeline, "crawl_site", lambda *_args, **_kwargs: CrawlPlan((), 0))
    monkeypatch.setattr(pipeline, "capture_pages", capture_nothing)


def test_one_round_processes_one_job_end_to_end(
    session: Session, session_factory: sessionmaker[Session], make_scan: Callable[..., Scan]
) -> None:
    scan = make_scan()
    job = queue.enqueue(session, JobKind.SCAN, {"scan_id": str(scan.id)})

    assert main.run_once(session_factory) is True
    # Nothing left to do on the next round.
    assert main.run_once(session_factory) is False

    session.expire_all()
    assert session.get_one(Scan, scan.id).status == ScanStatus.DONE
    assert session.get_one(Job, job.id).status == JobStatus.DONE


def test_crashing_scan_is_retried_then_failed_with_friendly_error(
    session: Session,
    session_factory: sessionmaker[Session],
    make_scan: Callable[..., Scan],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def explode(*_args: object) -> None:
        raise RuntimeError("browser crashed")

    monkeypatch.setattr(pipeline, "run_scan", explode)
    scan = make_scan()
    job = queue.enqueue(session, JobKind.SCAN, {"scan_id": str(scan.id)})

    # Run three rounds, making the retry due immediately each time instead of waiting.
    for _ in range(3):
        assert main.run_once(session_factory) is True
        session.execute(update(Job).where(Job.id == job.id).values(run_after=Job.created_at))
        session.commit()

    session.expire_all()
    failed_job = session.get_one(Job, job.id)
    failed_scan = session.get_one(Scan, scan.id)
    assert failed_job.status == JobStatus.FAILED
    assert "browser crashed" in (failed_job.last_error or "")
    assert failed_scan.status == ScanStatus.FAILED
    assert failed_scan.error == pipeline.SCAN_FAILED_MESSAGE


def test_worker_that_loses_its_lease_mid_scan_leaves_the_job_alone(
    session: Session,
    session_factory: sessionmaker[Session],
    make_scan: Callable[..., Scan],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Half-way through the scan, our lease is taken over: the reaper requeued the job and
    # another worker claimed it (attempts went up). Our next lease renewal must stop us.
    def scan_that_loses_its_lease(
        _session: Session, _scan_id: object, renew_lease: Callable[[], None]
    ) -> None:
        with session_factory() as other_worker:
            other_worker.execute(update(Job).values(attempts=Job.attempts + 1))
            other_worker.commit()
        renew_lease()

    monkeypatch.setattr(pipeline, "run_scan", scan_that_loses_its_lease)
    scan = make_scan()
    job = queue.enqueue(session, JobKind.SCAN, {"scan_id": str(scan.id)})

    assert main.run_once(session_factory) is True

    session.expire_all()
    taken_over = session.get_one(Job, job.id)
    # Still running for the new worker: not failed, not retried, no error written by us.
    assert taken_over.status == JobStatus.RUNNING
    assert taken_over.attempts == 2
    assert taken_over.last_error is None
    assert session.get_one(Scan, scan.id).status != ScanStatus.FAILED


class WorkerKilled(BaseException):
    """Stands in for SIGKILL: the worker stops dead, with no clean-up of any kind."""


def test_scan_of_a_killed_worker_is_finished_by_another_after_the_lease_expires(
    session: Session,
    session_factory: sessionmaker[Session],
    make_scan: Callable[..., Scan],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scan = make_scan()
    job = queue.enqueue(session, JobKind.SCAN, {"scan_id": str(scan.id)})

    # Worker A claims the job, saves one page, then is killed mid-scan.
    def capture_then_die(origin: str, _urls: object, *, on_page, **_kwargs: object) -> None:  # noqa: ANN001
        on_page(PageEvidence(url=origin + "/"), b"")
        raise WorkerKilled

    monkeypatch.setattr(pipeline, "capture_pages", capture_then_die)
    with session_factory() as worker_a:
        claimed = queue.claim_next(worker_a)
    assert claimed is not None
    with pytest.raises(WorkerKilled), session_factory() as worker_a:
        pipeline.run_scan(worker_a, scan.id, lambda: None)
    session.expire_all()
    assert session.get_one(Scan, scan.id).pages_scanned == 1  # A really was mid-scan

    # While A's lease is still valid nobody else may take the job.
    monkeypatch.setattr(pipeline, "capture_pages", capture_nothing)
    assert main.run_once(session_factory) is False

    # The lease runs out; worker B's next ordinary round takes the job and finishes it.
    session.execute(
        update(Job)
        .where(Job.id == job.id)
        .values(lease_expires_at=func.now() - timedelta(seconds=1))
    )
    session.commit()
    assert main.run_once(session_factory) is True

    session.expire_all()
    finished_job = session.get_one(Job, job.id)
    assert finished_job.status == JobStatus.DONE and finished_job.attempts == 2
    assert session.get_one(Scan, scan.id).status == ScanStatus.DONE
    # B started fresh: A's half-finished page is gone.
    assert session.scalar(select(func.count()).select_from(Page)) == 0


def _run_loop_briefly(monkeypatch: pytest.MonkeyPatch, cleanup: Callable[..., None]) -> None:
    """Run five rounds of the worker loop with the scheduler and queue stubbed out.

    Rounds are counted, not timed, so a slow test machine can't change the outcome.
    """
    import threading

    stop = threading.Event()
    rounds = 0

    def one_round(_factory) -> bool:
        nonlocal rounds
        rounds += 1
        if rounds >= 5:
            stop.set()
        return True  # "did a job": go round again at once, no waiting

    monkeypatch.setattr(main, "POLL_SECONDS", 0.01)  # the pause after a failed round
    monkeypatch.setattr(main, "run_scheduler", lambda _factory: None)
    monkeypatch.setattr(main, "run_once", one_round)
    monkeypatch.setattr(main, "run_cleanup", cleanup)
    main.run_forever(None, stop)  # type: ignore[arg-type]


def test_a_failed_cleanup_is_retried_sooner_than_a_day(monkeypatch: pytest.MonkeyPatch) -> None:
    # One database blip must not put off the next cleanup for 24 hours.
    monkeypatch.setattr(main.retention, "CLEANUP_RETRY_SECONDS", 0)
    calls: list[int] = []

    def flaky_cleanup(_factory) -> None:
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("database restarted")

    _run_loop_briefly(monkeypatch, flaky_cleanup)

    assert len(calls) == 2  # retried once, then a day away after the success


def test_a_successful_cleanup_waits_a_day(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main.retention, "CLEANUP_RETRY_SECONDS", 0)
    calls: list[int] = []
    _run_loop_briefly(monkeypatch, lambda _factory: calls.append(1))
    assert len(calls) == 1


def test_every_round_of_the_loop_beats(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """Review M9: the watchdog only stays quiet while the loop keeps beating."""
    import threading

    from adrian.worker.heartbeat import Heartbeat

    stop = threading.Event()
    beats: list[int] = []

    class CountingHeartbeat(Heartbeat):
        def beat(self) -> None:
            beats.append(1)
            super().beat()

    def one_round(_factory) -> bool:
        if len(beats) >= 3:
            stop.set()
        return True

    monkeypatch.setattr(main, "run_scheduler", lambda _factory: None)
    monkeypatch.setattr(main, "run_cleanup", lambda _factory: None)
    monkeypatch.setattr(main, "run_once", one_round)
    main.run_forever(None, stop, CountingHeartbeat(path=tmp_path / "beat"))  # type: ignore[arg-type]

    assert len(beats) == 3
