"""
Record what each AI answer was for and what it cost (M4, the daily AI budget).

Big picture: every paid AI call stores one `ai_cache` row. With its purpose and cost on the
row, "how much have we spent today?" is a single sum, so the enrich stage can stop once
`AI_DAILY_BUDGET_USD` is reached (ARCHITECTURE §11), without a separate spend table.

Revision ID: c3f8a2d1e9b7
Revises: a1d4c3b2e5f6
Create Date: 2026-12-03 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c3f8a2d1e9b7"
down_revision: str | None = "a1d4c3b2e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add ai_cache.purpose and ai_cache.cost_usd (existing rows: '' and 0)."""
    op.add_column(
        "ai_cache", sa.Column("purpose", sa.Text(), server_default=sa.text("''"), nullable=False)
    )
    op.add_column(
        "ai_cache", sa.Column("cost_usd", sa.Float(), server_default=sa.text("0"), nullable=False)
    )


def downgrade() -> None:
    """Drop both columns."""
    op.drop_column("ai_cache", "cost_usd")
    op.drop_column("ai_cache", "purpose")
