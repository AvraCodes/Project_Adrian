"""
Stage meter tests (worker/stage_meter.py).

Big picture: every scan records how long each stage took and its peak memory, so we can
tell whether a scan fits the 1 GB pilot machine (M9 D3). These tests feed the meter fake
memory readings, and a fake /proc folder, so they run the same on a Mac and on Linux.
"""

import itertools
import os
import time
from pathlib import Path

import pytest

from adrian.worker import stage_meter
from adrian.worker.stage_meter import StageMeter


def test_each_stage_records_its_seconds_and_its_highest_memory_reading() -> None:
    readings = itertools.chain([100.0, 350.5, 200.0], itertools.repeat(150.0))
    meter = StageMeter(read_mb=lambda: next(readings), interval_s=0.01)

    with meter.stage("capture"):
        # Long enough for the sampler to take several readings.
        time.sleep(0.1)
    with meter.stage("checks"):
        pass

    timings = meter.timings()
    assert timings["capture"] >= 0.1 and "checks" in timings
    assert timings["peak_mb"] == {"capture": 350.5, "checks": 150.0}


def test_without_a_memory_reading_only_seconds_are_recorded() -> None:
    """On a Mac (no /proc) the reader returns None: no `peak_mb` key at all."""
    meter = StageMeter(read_mb=lambda: None, interval_s=0.01)

    with meter.stage("discovery"):
        pass

    assert set(meter.timings()) == {"discovery"}


def test_a_stage_that_raises_is_still_recorded() -> None:
    meter = StageMeter(read_mb=lambda: 42.0, interval_s=0.01)

    with pytest.raises(RuntimeError), meter.stage("enrich"):
        raise RuntimeError("boom")

    assert "enrich" in meter.seconds and meter.peak_mb == {"enrich": 42.0}


def _fake_process(proc: Path, pid: int, parent: int, name: str, pss_kb: int) -> None:
    folder = proc / str(pid)
    folder.mkdir()
    (folder / "stat").write_text(f"{pid} ({name}) S {parent} 1 1 0 -1\n")
    (folder / "smaps_rollup").write_text(f"Rss: {pss_kb * 2} kB\nPss: {pss_kb} kB\n")


def test_process_tree_adds_up_this_process_and_everything_it_started(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Worker -> Playwright driver -> Chromium (+ a renderer); an unrelated process is left out."""
    me = os.getpid()
    _fake_process(tmp_path, me, 1, "python", 100 * 1024)
    _fake_process(tmp_path, 9001, me, "node", 50 * 1024)
    # A name with a space and a ")" must not confuse the parent-id parsing.
    _fake_process(tmp_path, 9002, 9001, "chrome) (x", 200 * 1024)
    _fake_process(tmp_path, 9003, 9002, "chrome", 25 * 1024)
    _fake_process(tmp_path, 9100, 1, "postgres", 999 * 1024)
    (tmp_path / "self").mkdir()  # not a process id: ignored
    monkeypatch.setattr(stage_meter, "PROC", tmp_path)

    assert stage_meter.process_tree_mb() == 375.0


def test_process_tree_is_none_without_proc(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(stage_meter, "PROC", tmp_path / "missing")

    assert stage_meter.process_tree_mb() is None
