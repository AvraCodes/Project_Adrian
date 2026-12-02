"""
Initial schema: sites, monitors, scans, pages, findings, jobs, ai_cache.

Big picture: the first set of tables Adrian needs to run a scan end to end
(docs/01-architecture/ARCHITECTURE.md §4). Generated with `alembic revision --autogenerate`
from adrian/db/models.py, then tidied by hand:
- enumerated columns are short text columns with a named CHECK constraint listing the
  allowed values (no native Postgres enums, so adding a value later is a one-line change);
- the partial unique index `uq_scans_one_active_per_site` allows only one queued/running
  scan per site.

Revision ID: c67198e8223b
Revises:
Create Date: 2026-12-02 01:51:53.635453
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# Identifiers Alembic uses to order migrations.
revision: str = "c67198e8223b"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamp_now(name: str) -> sa.Column:
    """A `timestamptz` column stamped by the database clock on insert."""
    return sa.Column(
        name, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def _empty_jsonb(name: str) -> sa.Column:
    """A JSONB column that starts as an empty object."""
    return sa.Column(
        name, postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
    )


def _allowed_values(column: str, values: list[str], name: str) -> sa.CheckConstraint:
    """CHECK constraint keeping a text column to a fixed list (matches models.text_enum)."""
    quoted = ", ".join(f"'{value}'" for value in values)
    # op.f() marks the name as final, so the naming convention in models.py does not
    # prefix it a second time.
    return sa.CheckConstraint(f"{column} IN ({quoted})", name=op.f(name))


def upgrade() -> None:
    """Create every table, then the indexes the queue, the API and the reports rely on."""
    # AI answers, reused for identical inputs so we never pay twice.
    op.create_table(
        "ai_cache",
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("result", postgresql.JSONB(), nullable=False),
        _timestamp_now("created_at"),
        sa.PrimaryKeyConstraint("key", name="pk_ai_cache"),
    )

    # The job queue (ADR-0003). Workers claim due jobs via the (status, run_after) index.
    op.create_table(
        "jobs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        _empty_jsonb("payload"),
        sa.Column("status", sa.String(20), server_default="queued", nullable=False),
        _timestamp_now("run_after"),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default=sa.text("3"), nullable=False),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        _timestamp_now("created_at"),
        sa.PrimaryKeyConstraint("id", name="pk_jobs"),
        _allowed_values("kind", ["scan"], "ck_jobs_job_kind"),
        _allowed_values("status", ["queued", "running", "done", "failed"], "ck_jobs_job_status"),
    )
    op.create_index("ix_jobs_status_run_after", "jobs", ["status", "run_after"])

    # Sites: the scan targets, one row per canonical origin.
    op.create_table(
        "sites",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("origin", sa.Text(), nullable=False),
        _timestamp_now("created_at"),
        sa.PrimaryKeyConstraint("id", name="pk_sites"),
        sa.UniqueConstraint("origin", name="uq_sites_origin"),
    )

    # Monitors: an owner watching a site (ADR-0014).
    op.create_table(
        "monitors",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("site_id", sa.UUID(), nullable=False),
        sa.Column("verification_token", sa.Text(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "rescan_every_hours", sa.Integer(), server_default=sa.text("168"), nullable=False
        ),
        _timestamp_now("created_at"),
        sa.ForeignKeyConstraint(["site_id"], ["sites.id"], name="fk_monitors_site_id_sites"),
        sa.PrimaryKeyConstraint("id", name="pk_monitors"),
    )
    op.create_index("ix_monitors_site_id", "monitors", ["site_id"])

    # Scans: one run against one site, with progress, timings, score and error.
    op.create_table(
        "scans",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("site_id", sa.UUID(), nullable=False),
        sa.Column("monitor_id", sa.UUID(), nullable=True),
        sa.Column("status", sa.String(20), server_default="queued", nullable=False),
        sa.Column("trigger", sa.String(20), server_default="manual", nullable=False),
        sa.Column("ruleset_version", sa.Text(), nullable=False),
        sa.Column("region", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        _empty_jsonb("stage_timings"),
        sa.Column("pages_found", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("pages_scanned", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("ai_used", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("notice_draft", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        _timestamp_now("created_at"),
        sa.CheckConstraint("score BETWEEN 0 AND 100", name=op.f("ck_scans_score_range")),
        _allowed_values("status", ["queued", "running", "done", "failed"], "ck_scans_scan_status"),
        _allowed_values("trigger", ["manual", "scheduled"], "ck_scans_scan_trigger"),
        sa.ForeignKeyConstraint(
            ["monitor_id"], ["monitors.id"], name="fk_scans_monitor_id_monitors"
        ),
        sa.ForeignKeyConstraint(["site_id"], ["sites.id"], name="fk_scans_site_id_sites"),
        sa.PrimaryKeyConstraint("id", name="pk_scans"),
    )
    op.create_index("ix_scans_monitor_id", "scans", ["monitor_id"])
    op.create_index("ix_scans_site_id_created_at", "scans", ["site_id", "created_at"])
    # At most one queued or running scan per site: makes "reuse the active scan" race-safe.
    op.create_index(
        "uq_scans_one_active_per_site",
        "scans",
        ["site_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running')"),
    )

    # Findings: one check's verdict; deleted together with their scan.
    op.create_table(
        "findings",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("scan_id", sa.UUID(), nullable=False),
        sa.Column("check_id", sa.Text(), nullable=False),
        sa.Column("result", sa.String(20), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("fix", sa.Text(), nullable=False),
        sa.Column("page_url", sa.Text(), nullable=True),
        _empty_jsonb("evidence"),
        sa.Column("fingerprint", sa.Text(), nullable=False),
        _timestamp_now("created_at"),
        _allowed_values("result", ["fail", "needs_review", "pass"], "ck_findings_finding_result"),
        _allowed_values(
            "severity", ["critical", "high", "medium", "low"], "ck_findings_finding_severity"
        ),
        sa.ForeignKeyConstraint(
            ["scan_id"], ["scans.id"], name="fk_findings_scan_id_scans", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_findings"),
    )
    op.create_index("ix_findings_scan_id", "findings", ["scan_id"])

    # Pages: each page visited in a scan, with its evidence; deleted with their scan.
    op.create_table(
        "pages",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("scan_id", sa.UUID(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("screenshot_key", sa.Text(), nullable=True),
        _empty_jsonb("evidence"),
        _timestamp_now("created_at"),
        sa.ForeignKeyConstraint(
            ["scan_id"], ["scans.id"], name="fk_pages_scan_id_scans", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_pages"),
    )
    op.create_index("ix_pages_scan_id", "pages", ["scan_id"])


def downgrade() -> None:
    """Drop everything, children before parents (indexes go with their tables)."""
    op.drop_table("pages")
    op.drop_table("findings")
    op.drop_table("scans")
    op.drop_table("monitors")
    op.drop_table("sites")
    op.drop_table("jobs")
    op.drop_table("ai_cache")
