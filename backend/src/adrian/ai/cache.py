"""
The AI answer cache, which is also the daily spend record.

Big picture: before paying for an AI call, look for the same question already answered. A
question is identified by a hash of its purpose, the model, the prompt's version and the
exact input text, so re-scanning an unchanged site makes no new calls, while a new prompt
version or a changed notice asks again. Each paid call writes one row with its cost, so
"spent today" is one sum (the AI_DAILY_BUDGET_USD cap, ARCHITECTURE §11).
"""

import hashlib
import uuid
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from adrian.db.models import AiCache

SEPARATOR = "\x1f"


def cache_key(purpose: str, model: str, prompt_version: int, input_text: str) -> str:
    """Stable id of one question: purpose + model + prompt version + exact input."""
    parts = (purpose, model, str(prompt_version), input_text)
    return hashlib.sha256(SEPARATOR.join(parts).encode()).hexdigest()


def get(session: Session, key: str) -> dict[str, Any] | None:
    """The cached answer for `key`, or None."""
    row = session.get(AiCache, key)
    return row.result if row is not None else None


def set_aside(session: Session, key: str) -> None:
    """Move a saved answer we can no longer read out of the way, and commit.

    The row is renamed rather than deleted, so its cost still counts towards today's
    spend if it was made today. The next answer for `key` is then saved as a fresh row.
    """
    try:
        session.execute(
            update(AiCache).where(AiCache.key == key).values(key=f"{key}:stale:{uuid.uuid4().hex}")
        )
        session.commit()
    except Exception:
        # Same as `put`: never leave the scan's shared session mid-failure.
        session.rollback()
        raise


def put(session: Session, key: str, purpose: str, result: dict[str, Any], cost_usd: float) -> None:
    """Save one answer (and what it cost) and commit, so the spend counts at once.

    If the write fails, roll the session back before re-raising: the scan shares this
    session, and a session left mid-failure would break the scan's later writes.
    """
    try:
        session.merge(AiCache(key=key, purpose=purpose, result=result, cost_usd=cost_usd))
        session.commit()
    except Exception:
        session.rollback()
        raise


def spent_today(session: Session) -> float:
    """Dollars spent on AI calls since midnight UTC (database clock)."""
    today = func.date_trunc("day", func.timezone("UTC", func.now()))
    total = session.scalar(
        select(func.coalesce(func.sum(AiCache.cost_usd), 0.0)).where(
            func.timezone("UTC", AiCache.created_at) >= today
        )
    )
    return float(total or 0.0)
