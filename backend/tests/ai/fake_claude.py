"""
A stand-in for the Anthropic client's `messages` API, for offline AI tests.

Big picture: tests must never call Claude or spend money. FakeMessages answers `parse(...)`
like the SDK does (parsed_output, stop_reason, usage) from answers the test queues up, and
records every request so tests can check what would have been sent.
"""

from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2


class FakeMessages:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self._answers: list[Callable[[dict[str, Any]], Any]] = []

    def reply(self, answer: dict[str, Any], stop_reason: str = "end_turn") -> None:
        """Queue an answer: built as the requested Pydantic type, like messages.parse."""

        def respond(request: dict[str, Any]) -> Any:
            parsed = request["output_format"].model_validate(answer) if answer else None
            return SimpleNamespace(
                parsed_output=parsed,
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

    def parse(self, **request: Any) -> Any:
        self.requests.append(request)
        if not self._answers:
            raise AssertionError("unexpected AI call: no answer queued")
        return self._answers.pop(0)(request)
