"""
The one place Adrian talks to Claude.

Big picture: the enrich stage asks a few questions per scan ("which of these fields are
personal data?", "does this notice explain withdrawal?"). Each question goes through `ask`,
which, in order:
1. returns a cached answer if this exact question was answered before (free);
2. returns None if there is no API key, or today's spend has reached AI_DAILY_BUDGET_USD;
3. calls Claude with a 30-second timeout and one retry, asking for JSON that must match a
   Pydantic model's schema (structured outputs), so we never parse free text;
4. records the call's cost from its token counts *before* looking at the answer (a cut-off
   or refused answer is billed too), then validates the JSON and saves and returns it.
The budget is a pre-call cutoff: a call that starts below the limit may end slightly above it.
Any failure (network, rate limit, refusal, cut-off answer) is logged and returns None: AI is
optional, and the checks fall back to their keyword rules (ADR-0005).

Input:  a Prompt (prompts.py), the input text, and the Pydantic model the answer must match
Output: an instance of that model, or None
"""

import logging
import uuid
from typing import Any, Protocol

import anthropic
from pydantic import BaseModel, ValidationError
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

    def create(self, **kwargs: Any) -> Any: ...


def json_schema(answer_type: type[BaseModel]) -> dict[str, Any]:
    """The answer model as a JSON schema structured outputs accept: no extra properties."""
    schema = answer_type.model_json_schema()

    def close(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object":
                node["additionalProperties"] = False
            for value in node.values():
                close(value)
        elif isinstance(node, list):
            for value in node:
                close(value)

    close(schema)
    return schema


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
            try:
                return answer_type.model_validate(cached)
            except ValidationError:
                # Saved in a shape this code no longer reads (e.g. the answer model changed
                # without a prompt version bump). Treat it as a miss and ask again.
                logger.warning(
                    "Cached AI answer for %s is unreadable; asking again", prompt.purpose
                )
                cache.set_aside(self._session, key)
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
            response = self._messages.create(
                model=model,
                max_tokens=max_tokens,
                system=prompt.text,
                messages=[{"role": "user", "content": input_text}],
                output_config=_output_config(prompt, answer_type),
            )
        except anthropic.APIError as error:
            # Network, rate limit, overload, bad request: AI is optional, the scan goes on.
            logger.warning("AI call for %s failed: %r", prompt.purpose, error)
            return None
        self.calls_made += 1

        # Count the cost first: a refused or cut-off answer is billed like any other.
        usage = response.usage
        cost = call_cost_usd(model, usage.input_tokens, usage.output_tokens)
        answer = (
            _valid_answer(response, answer_type) if response.stop_reason == "end_turn" else None
        )
        if answer is None:
            # Record the cost under a one-off key: it counts against the budget but is never
            # served as an answer, so the same question can be asked (and paid for) again.
            logger.warning("AI answer for %s unusable (%s)", prompt.purpose, response.stop_reason)
            failed_key = f"{key}:unusable:{uuid.uuid4().hex}"
            cache.put(self._session, failed_key, prompt.purpose, {"unusable": True}, cost)
            return None

        cache.put(self._session, key, prompt.purpose, answer.model_dump(mode="json"), cost)
        return answer


def _output_config(prompt: Prompt, answer_type: type[BaseModel]) -> dict[str, Any]:
    """JSON-schema output, plus the prompt's effort level when it sets one."""
    config: dict[str, Any] = {"format": {"type": "json_schema", "schema": json_schema(answer_type)}}
    if prompt.effort:
        config["effort"] = prompt.effort
    return config


def _valid_answer[Answer: BaseModel](response: Any, answer_type: type[Answer]) -> Answer | None:
    """The response's JSON text as `answer_type`, or None if it doesn't match."""
    text = next((block.text for block in response.content if block.type == "text"), None)
    if text is None:
        return None
    try:
        return answer_type.model_validate_json(text)
    except ValidationError:
        return None
