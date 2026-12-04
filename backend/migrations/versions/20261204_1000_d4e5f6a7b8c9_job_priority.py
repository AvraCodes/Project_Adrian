"""
Let people's own scans go ahead of scheduled re-scans (M7 review fix).

Big picture: the worker took jobs strictly oldest first, so a batch of weekly re-scans
queued by the scheduler could make someone who just pressed "Scan" wait for all of them.
Each job now carries a priority: 0 when a person is waiting, 1 for background work. The
worker takes the lowest priority number first, then the oldest.

Revision ID: d4e5f6a7b8c9
Revises: c3f8a2d1e9b7
Create Date: 2026-12-04 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4e5f6a7b8c9"
down_revision: str | None = "c3f8a2d1e9b7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add jobs.priority (existing rows: 0) and index the order the worker claims in."""
    op.add_column(
        "jobs",
        sa.Column("priority", sa.SmallInteger(), server_default=sa.text("0"), nullable=False),
    )
    # Scheduled re-scans already waiting in the queue are background work too, or they would
    # still go ahead of the next person's scan right after the upgrade.
    op.execute(
        """
        UPDATE jobs SET priority = 1
        WHERE status = 'queued'
          AND payload->>'scan_id' IN (SELECT id::text FROM scans WHERE trigger = 'scheduled')
        """
    )
    op.drop_index("ix_jobs_status_run_after", table_name="jobs")
    op.create_index(
        "ix_jobs_status_priority_run_after", "jobs", ["status", "priority", "run_after"]
    )


def downgrade() -> None:
    """Drop the column and restore the old index."""
    op.drop_index("ix_jobs_status_priority_run_after", table_name="jobs")
    op.create_index("ix_jobs_status_run_after", "jobs", ["status", "run_after"])
    op.drop_column("jobs", "priority")
