"""
One real call to Claude (M4 acceptance), run only when you ask for it.

Big picture: everything else in tests/ai uses a fake client. This test proves the real SDK
call, structured output and cost recording work end to end. It costs a fraction of a cent
and runs only with RUN_LIVE_AI=1 and an ANTHROPIC_API_KEY in the repository's .env:

    RUN_LIVE_AI=1 uv run pytest tests/ai/test_live_ai.py

(The test settings blank ANTHROPIC_API_KEY on purpose, so the key is read from .env here.)
"""

import os
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from adrian.ai.client import AiClient
from adrian.ai.notice import grade_notice

ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
NOTICE = (
    "We collect your name and email address when you create an account, and use them only "
    "to run your account. You can withdraw consent at any time from Settings > Privacy. "
    "We use Google Analytics cookies to measure visits."
)


def _key_from_env_file() -> str:
    for line in ENV_FILE.read_text().splitlines() if ENV_FILE.exists() else []:
        if line.startswith("ANTHROPIC_API_KEY="):
            return line.split("=", 1)[1].split("#")[0].strip()
    return ""


@pytest.mark.skipif(os.environ.get("RUN_LIVE_AI") != "1", reason="set RUN_LIVE_AI=1 to run")
def test_real_notice_grading_quotes_the_real_notice(session: Session) -> None:
    key = _key_from_env_file()
    if not key:
        pytest.skip("no ANTHROPIC_API_KEY in .env")
    ai = AiClient(session, api_key=key, daily_budget_usd=0.50)

    grade = grade_notice(ai, "claude-sonnet-5-5", NOTICE)

    assert grade is not None
    assert grade.explains_withdrawal is True
    assert grade.quotes, "the AI should quote the notice"
    # Asking again is served from the cache: no second paid call.
    calls = ai.calls_made
    grade_notice(ai, "claude-sonnet-5-5", NOTICE)
    assert ai.calls_made == calls
