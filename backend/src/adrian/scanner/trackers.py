"""
Tracker catalogue and request matcher.

Big picture: page capture records browser request URLs before any consent interaction. This
module matches their hostnames against a small local catalogue so later checks can identify
known third-party trackers without making network calls.
"""

import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict

TrackerCategory = Literal["advertising", "analytics", "session_replay", "tag_manager"]


class TrackerInfo(BaseModel):
    """One domain family, owner and broad purpose from the local data file."""

    model_config = ConfigDict(frozen=True)

    domain: str
    company: str
    category: TrackerCategory


@lru_cache(maxsize=1)
def tracker_catalogue() -> tuple[TrackerInfo, ...]:
    """Load the tracker list once; matching never contacts the listed companies."""
    data_path = Path(__file__).with_name("tracker_domains.toml")
    with data_path.open("rb") as catalogue_file:
        raw = tomllib.load(catalogue_file)
    return tuple(TrackerInfo.model_validate(item) for item in raw["tracker"])


def match_tracker(url: str) -> TrackerInfo | None:
    """Find the most specific catalogue domain that owns `url`, if it is known."""
    host = (urlsplit(url).hostname or "").rstrip(".").lower()
    matches = [
        tracker
        for tracker in tracker_catalogue()
        if host == tracker.domain or host.endswith(f".{tracker.domain}")
    ]
    return max(matches, key=lambda tracker: len(tracker.domain), default=None)
