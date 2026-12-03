"""
The one place Adrian talks to Claude.

Big picture: the enrich stage asks a few questions per scan ("which of these fields are
personal data?", "does this notice explain withdrawal?"). Each question goes through `ask`,
which, in order:
1. returns a cached answer if this exact question was answered before (free);
2. returns None if there is no API key, or today's spend has reached AI_DAILY_BUDGET_USD;
3. calls Claude with a 30-second timeout and one retry, asking for JSON that must match a
   Pydantic model (structured outputs), so we never parse free text;
4. works out the call's cost from its token counts, saves answer and cost, and returns it.
Any failure (network, rate limit, refusal, cut-off answer) is logged and returns None: AI is
optional, and the checks fall back to their keyword rules (ADR-0005).

Input:  a Prompt (prompts.py), the input text, and the Pydantic model the answer must match
Output: an instance of that model, or None
"""

import logging
import uuid
from typing import Any, Protocol

import anthropic
from pydantic import BaseModel
from sqlalchemy.orm import Session

from adrian.ai import cache
from adrian.ai.prompts import Prompt

logger = logging.getLogger("adrian.ai")

REQUEST_TIMEOUT_SECONDS = 30.0
MAX_RETRIES = 1

# Dollars per million tokens (input, output), from Anthropic's price list. An unknown model is
# charged at a deliberately high rate, so a typo in the model setting can't overspend quietly.
PRICES_PER_MILLION = {
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-opus-5-5": (4.00, 20.00),
}
UNKNOWN_MODEL_PRICE = (10.00, 50.00)


class _MessagesApi(Protocol):
    """The part of the Anthropic client we use (lets tests pass a fake)."""

    def parse(self, **kwargs: Any) -> Any: ...


def call_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """What a call cost, from its token counts and the model's price."""
    price_in, price_out = PRICES_PER_MILLION.get(model, UNKNOWN_MODEL_PRICE)
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


class AiClient:
    """Cached, budget-capped, never-failing access to Claude for one scan."""

    def __init__(
        self,
        session: Session,
        api_key: str,
        daily_budget_usd: float,
        messages: _MessagesApi | None = None,
    ) -> None:
        self._session = session
        self._budget = daily_budget_usd
        self.enabled = bool(api_key) or messages is not None
        self.calls_made = 0
        if messages is not None:
            self._messages: _MessagesApi | None = messages
        elif api_key:
            sdk = anthropic.Anthropic(
                api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS, max_retries=MAX_RETRIES
            )
            self._messages = sdk.messages
        else:
            self._messages = None

    def ask[Answer: BaseModel](
        self,
        prompt: Prompt,
        model: str,
        input_text: str,
        answer_type: type[Answer],
        max_tokens: int,
    ) -> Answer | None:
        """Answer one question, from the cache or Claude; None when AI can't help."""
        key = cache.cache_key(prompt.purpose, model, prompt.version, input_text)
        cached = cache.get(self._session, key)
        if cached is not None:
            return answer_type.model_validate(cached)
        if self._messages is None:
            return None
        spent = cache.spent_today(self._session)
        if spent >= self._budget:
            logger.warning("AI budget reached ($%.2f of $%.2f): skipping", spent, self._budget)
            return None
        return self._call(prompt, model, input_text, answer_type, max_tokens, key)

    def _call[Answer: BaseModel](
        self,
        prompt: Prompt,
        model: str,
        input_text: str,
        answer_type: type[Answer],
        max_tokens: int,
        key: str,
    ) -> Answer | None:
        """Make the paid call, record its cost, and keep only a complete, valid answer."""
        assert self._messages is not None
        try:
            response = self._messages.parse(
                model=model,
                max_tokens=max_tokens,
                system=prompt.text,
                messages=[{"role": "user", "content": input_text}],
                output_format=answer_type,
            )
        except anthropic.APIError as error:
            # Network, rate limit, overload, bad request: AI is optional, the scan goes on.
            logger.warning("AI call for %s failed: %r", prompt.purpose, error)
            return None
        self.calls_made += 1

        usage = response.usage
        cost = call_cost_usd(model, usage.input_tokens, usage.output_tokens)
        answer = getattr(response, "parsed_output", None)
        if response.stop_reason != "end_turn" or answer is None:
            # A refusal or a cut-off answer is still billed: record its cost under a one-off
            # key (so it counts against the budget but is never served as an answer).
            logger.warning("AI answer for %s unusable (%s)", prompt.purpose, response.stop_reason)
            failed_key = f"{key}:unusable:{uuid.uuid4().hex}"
            cache.put(self._session, failed_key, prompt.purpose, {"unusable": True}, cost)
            return None

        cache.put(self._session, key, prompt.purpose, answer.model_dump(mode="json"), cost)
        return answer
