"""
Logging setup: readable lines in development, one JSON object per line in production.

Big picture: when something goes wrong in production we want to find every log line of one
scan quickly. So while the worker handles a job it "binds" the job id and scan id, and the
pipeline names the stage it is in (capture, enrich, checks); every log line written in the
meantime carries those fields automatically. With LOG_FORMAT=json each line is a JSON object
a log service can search; with LOG_FORMAT=pretty (the default) it is a plain line with the
same fields at the end.

Input:  LOG_FORMAT from config.py; fields bound by worker/main.py and worker/pipeline.py
Output: configured root logger
"""

import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlsplit

# The fields every log line should carry, e.g. {"job_id": "12", "scan_id": "...", "stage": ...}.
# None outside any `log_fields` block. Each block gets its own dict, so changes made inside
# a block never outlive it.
_fields: ContextVar[dict[str, str] | None] = ContextVar("adrian_log_fields", default=None)


def _as_text(fields: dict[str, object]) -> dict[str, str]:
    return {key: str(value) for key, value in fields.items()}


@contextmanager
def log_fields(**fields: object) -> Iterator[None]:
    """Add fields to every log line written inside this block (restored afterwards)."""
    token = _fields.set({**(_fields.get() or {}), **_as_text(fields)})
    try:
        yield
    finally:
        _fields.reset(token)


def set_log_field(**fields: object) -> None:
    """Change a field until the enclosing `log_fields` block ends (e.g. the current stage).

    Outside any block it does nothing, so a stray call can't tag unrelated log lines.
    """
    current = _fields.get()
    if current is not None:
        current.update(_as_text(fields))


class _AddFields(logging.Filter):
    """Copies the bound fields onto each record so formatters can print them."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.adrian_fields = dict(_fields.get() or {})
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line: time, level, logger, message, bound fields, traceback."""

    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            **getattr(record, "adrian_fields", {}),
        }
        if record.exc_info:
            line["traceback"] = self.formatException(record.exc_info)
        return json.dumps(line, ensure_ascii=False)


class PrettyFormatter(logging.Formatter):
    """The usual readable line, with the bound fields appended as key=value."""

    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)s %(name)s %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        fields = getattr(record, "adrian_fields", {})
        if not fields:
            return text
        first_line, newline, rest = text.partition("\n")
        extra = " ".join(f"{key}={value}" for key, value in fields.items())
        return f"{first_line} [{extra}]{newline}{rest}"


def safe_url(url: str) -> str:
    """A URL fit for long-lived logs: scheme, host and path only.

    Query strings, fragments and user:password parts can carry tokens (password-reset
    links, tracking ids), so they never reach the logs (Codex M7 review).
    """
    # What people type often has no scheme ("shop.in/cart?x=1"); read it as host + path.
    has_scheme = "://" in url
    try:
        parts = urlsplit(url if has_scheme else f"//{url}")
        port = f":{parts.port}" if parts.port else ""
    except ValueError:
        return "<unparseable url>"
    prefix = f"{parts.scheme}://" if has_scheme else ""
    return f"{prefix}{parts.hostname or ''}{port}{parts.path}"


def setup_logging(log_format: Literal["pretty", "json"], level: int = logging.INFO) -> None:
    """Send all logs to stderr in the chosen format (replaces any earlier setup)."""
    handler = logging.StreamHandler()
    handler.addFilter(_AddFields())
    handler.setFormatter(JsonFormatter() if log_format == "json" else PrettyFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
