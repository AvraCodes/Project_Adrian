"""
Worker heartbeat (worker/heartbeat.py): a stuck loop is noticed and the worker restarts.
"""

import threading
import time
from pathlib import Path

from adrian.worker.heartbeat import Heartbeat


def test_a_beat_writes_the_file_and_keeps_the_loop_fresh(tmp_path: Path) -> None:
    heartbeat = Heartbeat(path=tmp_path / "beat", stale_after_s=60)
    heartbeat.beat()

    assert (tmp_path / "beat").exists()
    assert not heartbeat.is_stale()
    assert heartbeat.is_stale(now=time.monotonic() + 61)


def test_a_stuck_loop_triggers_a_restart(tmp_path: Path) -> None:
    stuck = threading.Event()
    heartbeat = Heartbeat(path=tmp_path / "beat", stale_after_s=0.05, on_stuck=stuck.set)
    heartbeat.beat()

    heartbeat.watch(threading.Event(), every_s=0.02)

    assert stuck.is_set()


def test_a_beating_loop_is_left_alone(tmp_path: Path) -> None:
    stuck = threading.Event()
    stop = threading.Event()
    heartbeat = Heartbeat(path=tmp_path / "beat", stale_after_s=0.2, on_stuck=stuck.set)
    watcher = threading.Thread(target=heartbeat.watch, args=(stop, 0.02))
    watcher.start()
    for _ in range(10):
        heartbeat.beat()
        time.sleep(0.03)
    stop.set()
    watcher.join(timeout=1)

    assert not stuck.is_set()


def test_an_unwritable_file_is_not_fatal(tmp_path: Path) -> None:
    heartbeat = Heartbeat(path=tmp_path / "missing-dir" / "beat")
    heartbeat.beat()

    assert not heartbeat.is_stale()
