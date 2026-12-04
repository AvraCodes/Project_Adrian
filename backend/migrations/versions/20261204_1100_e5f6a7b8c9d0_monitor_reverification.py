"""
Re-check ownership of monitored sites before each scheduled scan (ADR-0024, Q14).

Big picture: ownership used to be checked once. Now the scheduler checks again before each
re-scan; it counts failed checks in a row, and after two it pauses the monitor
(`verified_at` cleared) and records when, so the monitor page can say "verification lost".

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-12-04 11:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e5f6a7b8c9d0"
down_revision: str | None = "d4e5f6a7b8c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add monitors.verification_failures (existing rows: 0) and monitors.verification_lost_at."""
    op.add_column(
        "monitors",
        sa.Column(
            "verification_failures", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
    )
    op.add_column(
        "monitors", sa.Column("verification_lost_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    """Drop both columns."""
    op.drop_column("monitors", "verification_lost_at")
    op.drop_column("monitors", "verification_failures")
