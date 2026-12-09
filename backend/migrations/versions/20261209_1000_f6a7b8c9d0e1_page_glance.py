"""
A small "what we saw" note per page for the live scan view (pages.glance).

Big picture: while a scan runs, the web app polls every 2 seconds and shows one note per
page read so far. The worker stores that note in its own small column when it saves the
page, so the API never reads the large evidence column during a run. Existing rows stay
NULL; the API shows them with the path only.

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-12-09 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f6a7b8c9d0e1"
down_revision: str | None = "e5f6a7b8c9d0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add pages.glance (nullable JSONB; existing rows: NULL)."""
    op.add_column("pages", sa.Column("glance", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    """Drop pages.glance."""
    op.drop_column("pages", "glance")
