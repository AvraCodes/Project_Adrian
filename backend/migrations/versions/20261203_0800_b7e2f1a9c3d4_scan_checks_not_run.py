"""
Remember, per scan, which checks gave no result (crashed, or no page could be read).

Big picture: a report must not look complete when a check didn't run, and it must say so
using the checks that existed *when the scan ran*, not today's list. So the worker saves
the ids in `scans.checks_not_run` with the findings and score.

Revision ID: b7e2f1a9c3d4
Revises: c67198e8223b
Create Date: 2026-12-03 08:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b7e2f1a9c3d4"
down_revision: str | None = "c67198e8223b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add scans.checks_not_run, an empty list for every existing scan."""
    op.add_column(
        "scans",
        sa.Column(
            "checks_not_run",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Drop the column."""
    op.drop_column("scans", "checks_not_run")
