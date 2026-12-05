"""
Stage meter: how long each scan stage took and how much memory it needed at its peak.

Big picture: the pilot runs API, worker, web app and Postgres on one 1 GB machine (M9 plan,
part D). To know whether a scan fits, the pipeline (worker/pipeline.py) wraps each stage
(discovery, capture, enrich, checks) in `meter.stage(name)`. While a stage runs, a small
background thread samples the memory of the worker and every process it started (Playwright's
driver and Chromium) twice a second and keeps the highest value. The result is saved on the
scan as `stage_timings`, e.g.

    {"discovery": 4.1, "capture": 52.0, ..., "peak_mb": {"discovery": 95.2, "capture": 610.4}}

Memory is read from Linux's /proc (the VM and the Docker image are Linux). On a Mac laptop
there is no /proc, so only the seconds are recorded.
"""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

PROC = Path("/proc")
# How often memory is sampled while a stage runs. Short spikes between samples can be
# missed; the D3 runner (deploy/memtest/run.sh) also reads the container's exact peak.
SAMPLE_INTERVAL_SECONDS = 0.5


class StageMeter:
    """Collects seconds and peak memory (MB) per named stage of one scan."""

    def __init__(
        self,
        read_mb: Callable[[], float | None] | None = None,
        interval_s: float = SAMPLE_INTERVAL_SECONDS,
    ) -> None:
        self._read_mb = read_mb or process_tree_mb
        self._interval_s = interval_s
        self.seconds: dict[str, float] = {}
        self.peak_mb: dict[str, float] = {}

    @contextmanager
    def stage(self, name: str) -> Iterator[None]:
        """Time the block and sample memory in the background until it ends."""
        samples: list[float] = []
        stop = threading.Event()

        def sample() -> None:
            # One reading now, then one every interval until the stage ends.
            while True:
                value = self._read_mb()
                if value is not None:
                    samples.append(value)
                if stop.wait(self._interval_s):
                    return

        sampler = threading.Thread(target=sample, name=f"stage-meter-{name}", daemon=True)
        started = time.monotonic()
        sampler.start()
        try:
            yield
        finally:
            # Record the stage even when it raised, so a failed scan's log still shows it.
            stop.set()
            sampler.join()
            self.seconds[name] = round(time.monotonic() - started, 3)
            if samples:
                self.peak_mb[name] = round(max(samples), 1)

    def timings(self) -> dict[str, object]:
        """The `scans.stage_timings` value: seconds per stage, plus `peak_mb` when measured."""
        result: dict[str, object] = dict(self.seconds)
        if self.peak_mb:
            result["peak_mb"] = dict(self.peak_mb)
        return result


def process_tree_mb() -> float | None:
    """Memory used by this process and everything it started, in MB; None without /proc.

    Uses each process's proportional share (PSS): memory that several Chromium processes
    share is split between them, so adding them up doesn't count it twice.
    """
    if not PROC.is_dir():
        return None
    children = _children_by_parent()
    total_kb = 0
    pending = [os.getpid()]
    while pending:
        pid = pending.pop()
        total_kb += _pss_kb(pid)
        pending.extend(children.get(pid, []))
    return round(total_kb / 1024, 1)


def _children_by_parent() -> dict[int, list[int]]:
    """Map each parent process id to its children, from /proc/<pid>/stat."""
    children: dict[int, list[int]] = {}
    for entry in PROC.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text()
        except OSError:
            continue  # the process ended while we were looking
        # The process name sits in brackets and may contain spaces or ")", so the fields
        # after the last ")" are read: state, then the parent's id.
        fields = stat.rsplit(")", 1)[-1].split()
        if len(fields) > 1 and fields[1].isdigit():
            children.setdefault(int(fields[1]), []).append(int(entry.name))
    return children


def _pss_kb(pid: int) -> int:
    """One process's proportional memory in kB (0 if it has gone or can't be read)."""
    try:
        rollup = (PROC / str(pid) / "smaps_rollup").read_text()
    except OSError:
        return 0
    for line in rollup.splitlines():
        if line.startswith("Pss:"):
            return int(line.split()[1])
    return 0
