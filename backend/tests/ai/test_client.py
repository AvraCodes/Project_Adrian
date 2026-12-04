"""
Tests for the AI client (ai/client.py) and cache (ai/cache.py), with a fake Claude.

Big picture: the client must never spend money it shouldn't. These prove: no key means no
call; an answer is cached and reused; the daily budget stops calls; failures and refusals
return None (and a refusal's cost still counts against the budget).
"""

import pytest
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adrian.ai import cache
from adrian.ai.client import AiClient, call_cost_usd
from adrian.ai.prompts import load
from adrian.db.models import AiCache

from .fake_claude import FakeMessages

PROMPT = load("grade_notice")
MODEL = "claude-sonnet-5-5"


class Answer(BaseModel):
    verdict: str


def client(session: Session, fake: FakeMessages | None, budget: float = 5.0) -> AiClient:
    return AiClient(session, api_key="", daily_budget_usd=budget, messages=fake)


def test_no_key_means_no_call_and_no_answer(session: Session) -> None:
    ai = AiClient(session, api_key="", daily_budget_usd=5.0)
    assert ai.enabled is False
    assert ai.ask(PROMPT, MODEL, "notice text", Answer, 100) is None


def test_answer_is_cached_so_asking_again_costs_nothing(session: Session) -> None:
    fake = FakeMessages()
    fake.reply({"verdict": "complete"})
    ai = client(session, fake)

    first = ai.ask(PROMPT, MODEL, "notice text", Answer, 100)
    second = ai.ask(PROMPT, MODEL, "notice text", Answer, 100)

    assert first == second == Answer(verdict="complete")
    assert len(fake.requests) == 1  # the second answer came from the cache


def test_an_unreadable_cached_answer_is_asked_again(session: Session) -> None:
    # An answer saved in an older shape must not silently disable the AI for that input.
    key = cache.cache_key(PROMPT.purpose, MODEL, PROMPT.version, "notice text")
    cache.put(session, key, PROMPT.purpose, {"old_field": "x"}, 0.01)
    fake = FakeMessages()
    fake.reply({"verdict": "complete"})

    answer = client(session, fake).ask(PROMPT, MODEL, "notice text", Answer, 100)

    assert answer == Answer(verdict="complete") and len(fake.requests) == 1
    assert cache.get(session, key) == {"verdict": "complete"}
    # The old row is kept under another key, so its cost still counts today.
    assert session.scalar(select(func.count()).select_from(AiCache)) == 2


def test_a_changed_input_or_prompt_version_asks_again(session: Session) -> None:
    key = cache.cache_key("grade_notice", MODEL, 1, "notice text")
    assert key != cache.cache_key("grade_notice", MODEL, 2, "notice text")
    assert key != cache.cache_key("grade_notice", MODEL, 1, "notice text, edited")


def test_cost_is_recorded_from_token_counts(session: Session) -> None:
    fake = FakeMessages()
    fake.reply({"verdict": "ok"})
    client(session, fake).ask(PROMPT, MODEL, "notice text", Answer, 100)

    # 1000 input tokens at $2/M + 500 output tokens at $10/M.
    assert call_cost_usd(MODEL, 1000, 500) == 0.007
    assert abs(cache.spent_today(session) - 0.007) < 1e-9


def test_budget_reached_means_no_call(session: Session) -> None:
    session.add(AiCache(key="earlier", purpose="grade_notice", result={}, cost_usd=5.0))
    session.commit()
    fake = FakeMessages()

    assert client(session, fake, budget=5.0).ask(PROMPT, MODEL, "new text", Answer, 100) is None
    assert fake.requests == []


def test_network_failure_returns_none(session: Session) -> None:
    fake = FakeMessages()
    fake.fail()
    assert client(session, fake).ask(PROMPT, MODEL, "notice text", Answer, 100) is None


def test_refusal_returns_none_but_its_cost_counts(session: Session) -> None:
    fake = FakeMessages()
    fake.reply({}, stop_reason="refusal")
    ai = client(session, fake)

    assert ai.ask(PROMPT, MODEL, "notice text", Answer, 100) is None
    assert cache.spent_today(session) > 0
    # Never served as an answer: asking again makes a new call.
    fake.reply({"verdict": "ok"})
    assert ai.ask(PROMPT, MODEL, "notice text", Answer, 100) == Answer(verdict="ok")
    usable = session.scalar(
        select(func.count()).select_from(AiCache).where(AiCache.key.not_like("%:unusable:%"))
    )
    assert usable == 1


def test_the_system_prompt_is_the_prompt_file_without_comments(session: Session) -> None:
    fake = FakeMessages()
    fake.reply({"verdict": "ok"})
    client(session, fake).ask(PROMPT, MODEL, "notice text", Answer, 100)

    sent = fake.requests[0]
    assert sent["system"] == PROMPT.text and "<!--" not in sent["system"]
    assert sent["messages"] == [{"role": "user", "content": "notice text"}]


def test_a_cut_off_answer_is_counted_even_though_its_json_is_broken(session: Session) -> None:
    fake = FakeMessages()
    fake.reply('{"verdict": "comp', stop_reason="max_tokens")  # truncated JSON
    assert client(session, fake).ask(PROMPT, MODEL, "notice text", Answer, 100) is None
    assert cache.spent_today(session) > 0  # billed, so it counts against the budget


def test_a_complete_answer_that_does_not_match_the_schema_is_counted_and_dropped(
    session: Session,
) -> None:
    fake = FakeMessages()
    fake.reply({"wrong": "shape"})
    assert client(session, fake).ask(PROMPT, MODEL, "notice text", Answer, 100) is None
    assert cache.spent_today(session) > 0


def test_the_answer_schema_allows_no_extra_properties() -> None:
    from adrian.ai.client import json_schema

    assert json_schema(Answer)["additionalProperties"] is False


def test_a_failed_cache_write_leaves_the_session_usable(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_commit = session.commit
    calls = {"n": 0}

    def commit_that_fails_once() -> None:
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("database hiccup")
        real_commit()

    monkeypatch.setattr(session, "commit", commit_that_fails_once)
    with pytest.raises(RuntimeError):
        cache.put(session, "k", "grade_notice", {}, 0.01)
    # The scan's later writes still work on the same session.
    assert session.scalar(select(func.count()).select_from(AiCache)) == 0
