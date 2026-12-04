"""Query values never reach stored evidence (scanner/evidence.py `redact_url`)."""

from adrian.scanner.evidence import redact_url


def test_query_values_and_fragment_are_dropped_but_names_kept() -> None:
    url = "https://www.facebook.com/tr?id=123&ev=PageView&em=riya@agency.in#t=1"
    assert redact_url(url) == "https://www.facebook.com/tr?id=…&ev=…&em=…"


def test_url_without_query_is_unchanged() -> None:
    assert redact_url("https://shop.example.in/account") == "https://shop.example.in/account"
