"""
Database tables.

Big picture: this file describes every table Adrian keeps in Postgres, following
docs/01-architecture/ARCHITECTURE.md §4. The API inserts a `Site`, a `Scan` and a `Job`;
the worker claims the `Job`, fills in `Page` and `Finding` rows, and marks the `Scan` done.
`Monitor` is an owner watching a site (ADR-0014); `AiCache` stores AI answers so identical
inputs are never paid for twice. Alembic reads `Base.metadata` from here to generate
migrations (migrations/env.py).

Style notes:
- Enumerated columns (status, trigger, result, severity, kind) are plain text guarded by a
  CHECK constraint, not native Postgres enums, so adding a value later is a tiny migration.
- Every timestamp is `timestamptz` and `created_at` is filled by the database clock.
- Evidence and payloads are JSONB: their shape changes often while we tune checks, and the
  Pydantic models in scanner/evidence.py are the real schema (ARCHITECTURE §4).
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    SmallInteger,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Predictable constraint and index names, so migrations can refer to them by name and two
# developers generating the same migration get the same result.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Parent of every table class; holds the shared metadata Alembic compares against."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


# --- Allowed values for the enumerated columns -------------------------------------------


class ScanStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class ScanTrigger(StrEnum):
    MANUAL = "manual"
    SCHEDULED = "scheduled"


class FindingResult(StrEnum):
    FAIL = "fail"
    NEEDS_REVIEW = "needs_review"
    PASS = "pass"
    TIP = "tip"  # best-practice advice, costs no points (ADR-0021)


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class JobKind(StrEnum):
    SCAN = "scan"


def text_enum(enum_class: type[StrEnum], name: str) -> Enum:
    """A text column limited to the enum's values by a CHECK constraint (no native PG enum)."""
    # values_callable stores the lower-case values ("queued"), not the Python names ("QUEUED").
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=20,
        values_callable=lambda members: [member.value for member in members],
    )


def created_at_column() -> Mapped[datetime]:
    """`created_at`, stamped by the database clock when the row is inserted."""
    return mapped_column(DateTime(timezone=True), server_default=func.now())


# --- Tables -------------------------------------------------------------------------------


class Site(Base):
    """A website being scanned, identified by its canonical origin. Owns no settings."""

    __tablename__ = "sites"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    origin: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = created_at_column()


class Monitor(Base):
    """Someone watching a site: verification state and re-scan schedule (ADR-0014)."""

    __tablename__ = "monitors"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sites.id"), index=True)
    verification_token: Mapped[str] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rescan_every_hours: Mapped[int] = mapped_column(Integer, server_default=text("168"))
    # Ownership is re-checked before each scheduled scan (ADR-0024). Failed checks in a row;
    # after MAX_FAILED_CHECKS the monitor is paused: verified_at is cleared and this is set.
    verification_failures: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    verification_lost_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()


class Scan(Base):
    """One scan of one site: its progress, timings, score and (on failure) a friendly error."""

    __tablename__ = "scans"
    __table_args__ = (
        # At most one queued or running scan per site. This makes "reuse the active scan"
        # race-safe in the API and stops the scheduler creating duplicates (ARCHITECTURE §5).
        Index(
            "uq_scans_one_active_per_site",
            "site_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
        ),
        # A site's scan history is always listed newest first.
        Index("ix_scans_site_id_created_at", "site_id", "created_at"),
        CheckConstraint("score BETWEEN 0 AND 100", name="score_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sites.id"))
    # Null for one-off scans; set for scans a monitor scheduled.
    monitor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("monitors.id"), index=True)
    status: Mapped[ScanStatus] = mapped_column(
        text_enum(ScanStatus, "scan_status"), server_default=ScanStatus.QUEUED.value
    )
    trigger: Mapped[ScanTrigger] = mapped_column(
        text_enum(ScanTrigger, "scan_trigger"), server_default=ScanTrigger.MANUAL.value
    )
    # Filled by the caller from settings at insert time (ADR-0013), so no default here.
    ruleset_version: Mapped[str] = mapped_column(Text)
    region: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Seconds spent per stage, e.g. {"discovery": 3.0, "capture": 41.2, "enrich": 8.0,
    # "checks": 0.1}, plus "peak_mb" (peak memory per stage, Linux only) and "screenshots"
    # (count, median_kb, max_kb) when measured (worker/stage_meter.py, M9 D3).
    stage_timings: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    pages_found: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    pages_scanned: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    score: Mapped[int | None] = mapped_column(Integer)
    ai_used: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    notice_draft: Mapped[str | None] = mapped_column(Text)
    # Check ids that gave no result in this scan (crashed, or no page could be read), saved
    # at scan time so the report stays right after checks are added or removed later.
    checks_not_run: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    # Plain-language message shown to the user when the scan failed.
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at_column()


class Page(Base):
    """One page the scanner visited during a scan, with its raw evidence."""

    __tablename__ = "pages"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    # Deleting a scan deletes its pages (and retries clear them explicitly, ARCHITECTURE §12).
    scan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("scans.id", ondelete="CASCADE"), index=True
    )
    url: Mapped[str] = mapped_column(Text)
    http_status: Mapped[int | None] = mapped_column(Integer)
    title: Mapped[str | None] = mapped_column(Text)
    # A media-store key (storage/media.py), never a file path.
    screenshot_key: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    # A small "what we saw" note for the live scan view (reporting/glance.py), so polling
    # never reads the large evidence column. NULL on rows saved before it existed.
    glance: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    created_at: Mapped[datetime] = created_at_column()


class Finding(Base):
    """One check's verdict for a scan (site-wide, or for one page when page_url is set)."""

    __tablename__ = "findings"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    scan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("scans.id", ondelete="CASCADE"), index=True
    )
    check_id: Mapped[str] = mapped_column(Text)
    result: Mapped[FindingResult] = mapped_column(text_enum(FindingResult, "finding_result"))
    severity: Mapped[Severity] = mapped_column(text_enum(Severity, "finding_severity"))
    title: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    fix: Mapped[str] = mapped_column(Text)
    page_url: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    # Stable identity of this problem across scans, used for "what changed" (ADR-0013).
    fingerprint: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at_column()


class Job(Base):
    """A unit of background work in the Postgres job queue (ADR-0003, worker/queue.py)."""

    __tablename__ = "jobs"
    __table_args__ = (
        # Workers look for "queued jobs that are due", most urgent then oldest first; this
        # index serves that.
        Index("ix_jobs_status_priority_run_after", "status", "priority", "run_after"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    kind: Mapped[JobKind] = mapped_column(text_enum(JobKind, "job_kind"))
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    status: Mapped[JobStatus] = mapped_column(
        text_enum(JobStatus, "job_status"), server_default=JobStatus.QUEUED.value
    )
    # 0 = a person is waiting for this; 1 = background work (scheduled re-scans, cleanup).
    # Workers take the lowest number first (worker/queue.py claim_next).
    priority: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    # The job may not start before this time; retries push it into the future (backoff).
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    max_attempts: Mapped[int] = mapped_column(Integer, server_default=text("3"))
    # While running: if this time passes, the worker is presumed dead and the job comes back.
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at_column()


class AiCache(Base):
    """A saved AI answer, keyed by a hash of purpose + model + prompt version + input."""

    __tablename__ = "ai_cache"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    # What the answer was for ("classify_fields", "grade_notice", "draft_notice").
    purpose: Mapped[str] = mapped_column(Text, server_default=text("''"))
    result: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # What the call that produced this answer cost. Every paid call stores exactly one row,
    # so today's spend is the sum of today's rows (the daily budget, ARCHITECTURE §11).
    cost_usd: Mapped[float] = mapped_column(Float, server_default=text("0"))
    created_at: Mapped[datetime] = created_at_column()
