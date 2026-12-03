"""
Tiny builders for hand-made evidence, so each check test reads like the page it describes.

Big picture: check tests never start a browser. They build the `PageEvidence` a scan
would have produced (a form, a footer, a banner) and hand it to the check directly.
"""

from typing import Any

from adrian.scanner.evidence import (
    BannerEvidence,
    EnrichedSiteEvidence,
    FieldEvidence,
    FormEvidence,
    PageEvidence,
    SiteEvidence,
)

ORIGIN = "https://shop.example.in"
PRIVACY = f"{ORIGIN}/privacy"


def field(name: str, input_type: str = "text", **extra: Any) -> FieldEvidence:
    return FieldEvidence(tag="input", input_type=input_type, name=name, **extra)


def form(*fields: FieldEvidence, action: str = f"{ORIGIN}/submit", links=()) -> FormEvidence:
    return FormEvidence(action=action, method="POST", fields=list(fields), notice_links=list(links))


def page(
    path: str = "/",
    *,
    forms=(),
    footer=(PRIVACY,),
    text: str = "",
    banner: BannerEvidence | None = None,
    **extra: Any,
) -> PageEvidence:
    return PageEvidence(
        url=f"{ORIGIN}{path}",
        http_status=extra.pop("http_status", 200),
        forms=list(forms),
        footer_links=list(footer),
        visible_text=text,
        banner=banner or BannerEvidence(),
        **extra,
    )


def site(*pages: PageEvidence) -> EnrichedSiteEvidence:
    return EnrichedSiteEvidence(evidence=SiteEvidence(origin=ORIGIN, pages=list(pages)))


def results(findings) -> list[tuple[str, str | None]]:
    """(result, page path) pairs: what most assertions care about."""
    return [
        (f.result.value, f.page_url.removeprefix(ORIGIN) if f.page_url else None) for f in findings
    ]
