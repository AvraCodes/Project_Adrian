"""C11: personal data is sent over HTTPS (checks/c11_sent_securely.py)."""

from adrian.checks.c11_sent_securely import SentSecurely
from adrian.scanner.evidence import PageEvidence

from .evidence_builders import field, form, page, results, site

check = SentSecurely()


def test_form_posting_to_http_fails() -> None:
    signup = form(field("email", "email"), action="http://shop.example.in/account")
    findings = check.run(site(page("/signup", forms=[signup])))

    assert results(findings) == [("fail", "/signup")]
    assert findings[0].identity == ("form-action-http", "/account")


def test_page_with_form_over_http_fails() -> None:
    insecure = PageEvidence(
        url="http://shop.example.in/signup",
        forms=[form(field("email", "email"), action="https://shop.example.in/account")],
    )
    findings = check.run(site(insecure))

    assert [(f.result.value, f.page_url) for f in findings] == [
        ("fail", "http://shop.example.in/signup")
    ]
    assert findings[0].identity == ("page-over-http",)


def test_https_form_passes() -> None:
    signup = form(field("email", "email"), action="https://shop.example.in/account")
    assert results(check.run(site(page("/signup", forms=[signup])))) == [("pass", None)]


def test_local_test_sites_count_as_secure() -> None:
    local = PageEvidence(
        url="http://127.0.0.1:8123/signup",
        forms=[form(field("email", "email"), action="http://localhost:8123/account")],
    )
    assert results(check.run(site(local))) == [("pass", None)]
