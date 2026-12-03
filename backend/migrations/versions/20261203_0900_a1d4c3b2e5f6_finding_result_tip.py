"""
Allow a fourth finding result, `tip`: best-practice advice that costs no points (ADR-0021).

Big picture: `findings.result` is a short text column kept to a fixed list by a CHECK
constraint (see the initial schema). This swaps that constraint for one that also allows
"tip". Going back down turns any tips into "needs_review" first, so the old constraint holds.

Revision ID: a1d4c3b2e5f6
Revises: c67198e8223b
Create Date: 2026-12-03 09:00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a1d4c3b2e5f6"
down_revision: str | None = "c67198e8223b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CONSTRAINT = "ck_findings_finding_result"


def upgrade() -> None:
    """Replace the allowed-results constraint with one that includes 'tip'."""
    op.drop_constraint(op.f(CONSTRAINT), "findings", type_="check")
    op.create_check_constraint(
        op.f(CONSTRAINT), "findings", "result IN ('fail', 'needs_review', 'pass', 'tip')"
    )


def downgrade() -> None:
    """Turn tips into needs_review, then restore the original three-value constraint."""
    op.execute("UPDATE findings SET result = 'needs_review' WHERE result = 'tip'")
    op.drop_constraint(op.f(CONSTRAINT), "findings", type_="check")
    op.create_check_constraint(
        op.f(CONSTRAINT), "findings", "result IN ('fail', 'needs_review', 'pass')"
    )
