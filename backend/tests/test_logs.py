"""
Logging setup (adrian/logs.py).

Big picture: with LOG_FORMAT=json every line is a JSON object carrying the job, scan and
stage it belongs to; the fields disappear once the job's block ends.
"""

import io
import json
import logging
from collections.abc import Iterator

import pytest

from adrian.logs import log_fields, set_log_field, setup_logging


@pytest.fixture
def captured_root() -> Iterator[None]:
    """Restore the root logger's handlers and level after the test."""
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


def log_and_read(log_format: str) -> list[str]:
    setup_logging(log_format)  # type: ignore[arg-type]
    stream = io.StringIO()
    logging.getLogger().handlers[0].setStream(stream)  # type: ignore[attr-defined]
    log = logging.getLogger("adrian.test")
    with log_fields(job_id=7, scan_id="abc"):
        set_log_field(stage="capture")
        log.info("page %d saved", 1)
    log.info("idle")
    return stream.getvalue().splitlines()


def test_json_lines_carry_the_bound_fields_until_the_block_ends(captured_root: None) -> None:
    inside, outside = (json.loads(line) for line in log_and_read("json"))

    assert inside["message"] == "page 1 saved"
    assert inside["level"] == "INFO" and inside["logger"] == "adrian.test"
    assert (inside["job_id"], inside["scan_id"], inside["stage"]) == ("7", "abc", "capture")
    assert "job_id" not in outside and "stage" not in outside


def test_json_lines_include_the_traceback(captured_root: None) -> None:
    setup_logging("json")
    stream = io.StringIO()
    logging.getLogger().handlers[0].setStream(stream)  # type: ignore[attr-defined]
    try:
        raise ValueError("boom")
    except ValueError:
        logging.getLogger("adrian.test").exception("failed")

    line = json.loads(stream.getvalue())
    assert "ValueError: boom" in line["traceback"]


def test_pretty_lines_append_the_fields(captured_root: None) -> None:
    inside, outside = log_and_read("pretty")

    assert inside.endswith("page 1 saved [job_id=7 scan_id=abc stage=capture]")
    assert outside.endswith("idle")


def test_setting_a_field_outside_any_block_does_nothing(captured_root: None) -> None:
    set_log_field(stage="capture")  # e.g. the pipeline run directly by a test

    assert log_and_read("pretty")[1].endswith("idle")


def test_safe_url_drops_query_fragment_and_credentials() -> None:
    from adrian.logs import safe_url

    assert (
        safe_url("https://user:pw@shop.in:8443/reset?token=abc#x") == "https://shop.in:8443/reset"
    )
    assert safe_url("shop.in/cart?session=123") == "shop.in/cart"
    assert safe_url("http://[::1") == "<unparseable url>"
