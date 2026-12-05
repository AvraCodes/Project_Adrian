"""
Worker heartbeat: notice a worker that has stopped making progress, and restart it.

Big picture: on the pilot there is one worker, and it also takes back jobs from dead
workers (worker/main.py). If its loop ever hangs, no scan runs again and nobody notices.
So every round of the loop "beats": it records the time and touches a small file.

- A watchdog thread checks the time. If the loop hasn't beaten for STALE_AFTER_SECONDS
  (longer than any scan is allowed to take), it ends the process with exit code 1. Docker's
  `restart: unless-stopped` then starts a fresh worker, and the stuck job's lease expires
  and is retried (worker/queue.py).
- The file is for Docker's healthcheck (deploy/docker-compose.prod.yml), so
  `docker compose ps` shows the worker as unhealthy while it is stuck.

Input:  beat() calls from the worker loop
Output: the heartbeat file, and a process exit when the loop is stuck
"""

import logging
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path

logger = logging.getLogger(__name__)

# A scan has a hard 6-minute limit and AI drafting a few retries of 30 s, so 15 minutes
# without a beat means the loop is stuck, not busy. The healthcheck uses the same limit.
STALE_AFTER_SECONDS = 15 * 60
CHECK_EVERY_SECONDS = 30
HEARTBEAT_FILE = Path("/tmp/adrian-worker-heartbeat")


class Heartbeat:
    """The loop's last sign of life, plus the watchdog that acts on it."""

    def __init__(
        self,
        path: Path = HEARTBEAT_FILE,
        stale_after_s: float = STALE_AFTER_SECONDS,
        on_stuck: Callable[[], None] | None = None,
    ) -> None:
        self._path = path
        self._stale_after_s = stale_after_s
        # By default a stuck loop ends the process at once: a hung thread can't be trusted
        # to shut down cleanly, and the job's lease makes the work safe to retry.
        self._on_stuck = on_stuck or (lambda: os._exit(1))
        self._last_beat = time.monotonic()

    def beat(self) -> None:
        """Record that the loop is alive. A failed file write is logged, never fatal."""
        self._last_beat = time.monotonic()
        try:
            self._path.touch()
        except OSError as error:
            logger.warning("could not write the heartbeat file: %s", type(error).__name__)

    def is_stale(self, now: float | None = None) -> bool:
        """True when the loop hasn't beaten for longer than the limit."""
        current = now if now is not None else time.monotonic()
        return current - self._last_beat > self._stale_after_s

    def watch(self, stop: threading.Event, every_s: float = CHECK_EVERY_SECONDS) -> None:
        """Check every `every_s` seconds until `stop` is set; call `on_stuck` if stale."""
        while not stop.wait(every_s):
            if self.is_stale():
                logger.error(
                    "Worker loop has not made progress for %.0f s; restarting",
                    self._stale_after_s,
                )
                self._on_stuck()
                return

    def start_watchdog(self, stop: threading.Event) -> threading.Thread:
        """Run `watch` in a background thread that never keeps the process alive."""
        thread = threading.Thread(target=self.watch, args=(stop,), name="heartbeat", daemon=True)
        thread.start()
        return thread
