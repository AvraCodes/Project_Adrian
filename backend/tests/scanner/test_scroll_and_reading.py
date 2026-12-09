"""
Scrolling and fuller page reading (M9 C1 and E4), in a real Chromium.

Big picture: real sites hide the privacy link in footers that only load when scrolled into
view, build forms without a `<form>` element, use `<div class="site-footer">` footers, and
put the withdrawal section deep inside long notices. Each test serves a small inline page
that does exactly one of these and checks that capture (and, where it matters, the check)
now sees it. Tracker hosts are stubbed, so nothing leaves the test machine.
"""

import ipaddress
import time

import pytest

from adrian.checks.c05_trackers_before_consent import TrackersBeforeConsent
from adrian.checks.c07_withdraw_consent import WithdrawConsent
from adrian.scanner import egress_proxy, net_guard, page_capture
from adrian.scanner.egress_proxy import EgressProxy
from adrian.scanner.evidence import EnrichedSiteEvidence, PageEvidence, SiteEvidence
from adrian.scanner.page_capture import capture_pages

USER_AGENT = "AdrianBot-Test/1.0"

# A tall page whose footer (with the privacy link) and a Meta Pixel request appear only
# when the bottom of the page scrolls into view, as lazy footers do on real sites.
LAZY_FOOTER_PAGE = """<!doctype html><html><head><title>Lazy shop</title></head><body>
<h1>Welcome</h1><p>Our products.</p>
<div style="height: 3000px">Scroll down</div>
<div id="sentinel">end</div>
<script>
  new IntersectionObserver((entries, observer) => {
    if (!entries.some((entry) => entry.isIntersecting)) return;
    observer.disconnect();
    const footer = document.createElement('footer');
    footer.innerHTML = '<a href="/privacy-policy">Privacy policy</a>';
    document.body.appendChild(footer);
    new Image().src = 'https://connect.facebook.net/tr?id=1&ev=PageView';
  }).observe(document.getElementById('sentinel'));
</script></body></html>"""

# Inputs with no <form>, the way React sites often build a contact form, next to a search
# box and a lone quantity input (neither is a form we should report).
FORMLESS_PAGE = """<!doctype html><html><head><title>Contact</title></head><body>
<header><div><input type="search" name="q" placeholder="Search"><button>Search</button></div>
</header>
<section class="contact"><h2>Write to us</h2>
  <div class="field"><label for="n">Name</label><input id="n" name="name"></div>
  <div class="field"><label for="e">Email</label><input id="e" name="email" type="email"></div>
  <button type="button">Send message</button>
</section>
<article><input name="quantity" type="number" value="1"></article>
<div class="site-footer"><a href="/privacy-policy">Privacy</a> <a href="/terms">Terms</a></div>
</body></html>"""

WITHDRAWAL = "To withdraw consent, email privacy@shop.example.in or use account settings."


def _long_notice() -> str:
    """A notice whose withdrawal section starts after about 30 000 characters of text."""
    filler = "<p>" + "We describe how we handle your data in detail. " * 640 + "</p>"
    return (
        "<!doctype html><html><head><title>Privacy policy</title></head><body>"
        f"<h1>Privacy policy</h1>{filler}<h2>Your choices</h2><p>{WITHDRAWAL}</p></body></html>"
    )


def _capture(origin: str, paths: tuple[str, ...], **overrides) -> page_capture.CaptureResult:
    """Capture through a real checking proxy with test-friendly defaults."""
    options = {"page_timeout_s": 15, "polite_delay_s": 0} | overrides
    with EgressProxy(allow_private=True) as proxy:
        return capture_pages(
            origin,
            tuple(f"{origin}{path}" for path in paths),
            pages_found=len(paths),
            proxy_url=proxy.url,
            user_agent=USER_AGENT,
            allow_private=True,
            **options,
        )


def _site(*pages: PageEvidence) -> EnrichedSiteEvidence:
    return EnrichedSiteEvidence(evidence=SiteEvidence(origin="http://127.0.0.1", pages=[*pages]))


@pytest.fixture
def offline_tracker(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make connect.facebook.net look public, and refuse its connections without leaving."""
    real_resolve_host = net_guard.resolve_host
    real_create_connection = egress_proxy.socket.create_connection

    def resolve(host: str) -> list[net_guard.IPAddress]:
        if host == "connect.facebook.net":
            return [ipaddress.ip_address("8.8.8.8")]
        return real_resolve_host(host)

    def connect(address, *args, **kwargs):
        if str(address[0]) == "8.8.8.8":
            raise OSError("offline tracker stub")
        return real_create_connection(address, *args, **kwargs)

    monkeypatch.setattr(net_guard, "resolve_host", resolve)
    monkeypatch.setattr(egress_proxy.socket, "create_connection", connect)


def test_lazy_footer_is_read_and_scroll_tracker_is_not_reported_by_c05(
    chromium_available, offline_tracker, monkeypatch: pytest.MonkeyPatch, serve_routes
) -> None:
    """C1: scrolling wakes the footer; the tracker it fires is "after_scroll", not a C05 hit.

    Also measures what scrolling costs on this page: at most 4 s more than without it.
    """
    with serve_routes({"/": LAZY_FOOTER_PAGE}) as origin:
        # Without scrolling (no budget) the lazy footer never appears.
        monkeypatch.setattr(page_capture, "SCROLL_BUDGET_PER_SCAN_S", 0.0)
        started = time.monotonic()
        unscrolled = _capture(origin, ("/",)).evidence.pages[0]
        seconds_without_scroll = time.monotonic() - started
        monkeypatch.undo()
        started = time.monotonic()
        scrolled = _capture(origin, ("/",)).evidence.pages[0]
        seconds_with_scroll = time.monotonic() - started

    privacy_link = f"{origin}/privacy-policy"
    assert privacy_link not in unscrolled.footer_links
    assert privacy_link in scrolled.footer_links
    pixel = [request for request in scrolled.requests if "connect.facebook.net" in request.url]
    assert [request.phase for request in pixel] == ["after_scroll"]
    assert all(request.phase == "load" for request in scrolled.requests if request not in pixel)
    findings = TrackersBeforeConsent().run(_site(scrolled))
    assert [finding.result.value for finding in findings] == ["pass"]
    print(f"capture without scroll {seconds_without_scroll:.2f}s, with {seconds_with_scroll:.2f}s")
    assert seconds_with_scroll - seconds_without_scroll <= 4.0


def test_scrolling_stops_when_the_scan_budget_is_spent(
    chromium_available, monkeypatch: pytest.MonkeyPatch, serve_routes
) -> None:
    """C1: once the per-scan scroll budget is used up, later pages are not scrolled."""
    monkeypatch.setattr(page_capture, "SCROLL_BUDGET_PER_SCAN_S", 0.01)
    with serve_routes({"/": LAZY_FOOTER_PAGE, "/again": LAZY_FOOTER_PAGE}) as origin:
        first, second = _capture(origin, ("/", "/again")).evidence.pages
    # The first page spent the (tiny) budget; the second page was read as loaded.
    assert all(request.phase == "load" for request in second.requests)
    assert f"{origin}/privacy-policy" not in second.footer_links
    assert first.capture_error is None


def test_formless_inputs_with_a_submit_button_are_read_as_a_form(
    chromium_available, serve_routes
) -> None:
    """E4: a React-style input group counts as a form; search and lone inputs do not.
    A `div.site-footer` footer's links are footer links."""
    with serve_routes({"/contact": FORMLESS_PAGE}) as origin:
        page = _capture(origin, ("/contact",)).evidence.pages[0]

    assert len(page.forms) == 1
    contact = page.forms[0]
    assert [field.name for field in contact.fields] == ["name", "email"]
    assert [field.label for field in contact.fields] == ["Name", "Email"]
    assert contact.action == f"{origin}/contact"
    assert page.footer_links == [f"{origin}/privacy-policy", f"{origin}/terms"]


def test_long_notice_keeps_withdrawal_text_at_30000_characters(
    chromium_available, serve_routes
) -> None:
    """E4: a page ranked as a notice keeps 60 000 characters, so C07 sees late withdrawal text;
    the same page not ranked as a notice is cut at 12 000."""
    banner_home = (
        "<!doctype html><html><head><title>Shop</title></head><body><h1>Shop</h1>"
        "<div id='cookie-banner'>We use cookies. <button>Accept</button></div>"
        "<footer><a href='/privacy'>Privacy</a></footer></body></html>"
    )
    with serve_routes({"/": banner_home, "/privacy": _long_notice()}) as origin:
        as_notice = _capture(origin, ("/", "/privacy"), is_notice=lambda u: u.endswith("/privacy"))
        not_notice = _capture(origin, ("/privacy",))

    home, notice = as_notice.evidence.pages
    assert notice.visible_text.index("To withdraw consent") > 30_000
    assert len(not_notice.evidence.pages[0].visible_text) == page_capture.VISIBLE_TEXT_LIMIT
    findings = WithdrawConsent().run(_site(home, notice))
    assert [(finding.result.value, finding.page_url) for finding in findings] == [
        ("pass", f"{origin}/privacy")
    ]
