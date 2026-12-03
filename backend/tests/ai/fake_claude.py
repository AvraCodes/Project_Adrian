"""
A stand-in for the Anthropic client's `messages` API, for offline AI tests.

Big picture: tests must never call Claude or spend money. FakeMessages answers `create(...)`
like the SDK does (content text, stop_reason, usage) from answers the test queues up, and
records every request so tests can check what would have been sent.
"""

import json
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2


class FakeMessages:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self._answers: list[Callable[[dict[str, Any]], Any]] = []

    def reply(self, answer: dict[str, Any] | str, stop_reason: str = "end_turn") -> None:
        """Queue an answer: a dict is sent as its JSON text; a str is sent as-is."""
        text = answer if isinstance(answer, str) else json.dumps(answer)

        def respond(request: dict[str, Any]) -> Any:
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text=text)],
                stop_reason=stop_reason,
                usage=SimpleNamespace(input_tokens=1000, output_tokens=500),
            )

        self._answers.append(respond)

    def fail(self) -> None:
        """Queue a network failure, as the SDK raises it."""

        def respond(request: dict[str, Any]) -> Any:
            raise anthropic.APIConnectionError(
                request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
            )

        self._answers.append(respond)

    def create(self, **request: Any) -> Any:
        self.requests.append(request)
        if not self._answers:
            raise AssertionError("unexpected AI call: no answer queued")
        return self._answers.pop(0)(request)
