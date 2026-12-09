"""
Evidence models shared across the scanner, AI and check pillars.

Big picture: page capture stores these plain facts about a public website. The AI pillar may
add optional annotations to `EnrichedSiteEvidence`, while checks read the same data without
importing AI code. Form field values and cookie values are never part of these models.
"""

from typing import Literal
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field


def redact_url(url: str) -> str:
    """The URL with every query value replaced by "…" and no #fragment.

    Tracker and form URLs can carry an email address, an OTP or a token in their query
    string (`?email=…`). Evidence is stored and shown in reports, so we keep only what a
    check needs (host, path, parameter names) and store as little as possible (rule 13).
    """
    parts = urlsplit(url)
    if not parts.query and not parts.fragment:
        return url
    names = [pair.split("=", 1)[0] for pair in parts.query.split("&") if pair]
    query = "&".join(f"{name}=…" for name in names)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


class EvidenceModel(BaseModel):
    """Evidence rejects unexpected fields so captured data does not grow silently."""

    model_config = ConfigDict(extra="forbid")


class FieldEvidence(EvidenceModel):
    """Public details about one form control; the contents a visitor types are excluded."""

    tag: str
    input_type: str | None = None
    name: str | None = None
    element_id: str | None = None
    label: str | None = None
    placeholder: str | None = None
    required: bool = False
    default_checked: bool | None = None
    options: list[str] = Field(default_factory=list)


class FormEvidence(EvidenceModel):
    """A form's public action, method and field descriptions, with no submitted values."""

    action: str
    method: str
    fields: list[FieldEvidence] = Field(default_factory=list)
    notice_links: list[str] = Field(default_factory=list)
    # Text and links of the form's nearest container (or of the form itself when that
    # container is the whole page), so a notice placed next to the form is seen (C03).
    context_text: str = ""
    context_links: list[str] = Field(default_factory=list)


class RequestRecord(EvidenceModel):
    """A browser request observed before any interaction, including requests that fail."""

    url: str
    method: str
    resource_type: str
    status_code: int | None = None
    failure: str | None = None
    # "load": made while the page loaded, before anyone touched it. "after_scroll": made
    # once capture scrolled the page down to wake lazy footers (M9 C1). Trackers-before-
    # consent checks (C05, C12) read only "load" requests; old evidence has no field and
    # reads as "load".
    phase: Literal["load", "after_scroll"] = "load"


class CookieRecord(EvidenceModel):
    """Cookie metadata only; cookie values are intentionally never stored."""

    name: str
    domain: str
    path: str = "/"
    expires: float | None = None
    http_only: bool = False
    secure: bool = False
    same_site: str | None = None


class BannerEvidence(EvidenceModel):
    """Visible consent prompt and the button labels found inside its container."""

    detected: bool = False
    text: str = ""
    accept_buttons: list[str] = Field(default_factory=list)
    reject_buttons: list[str] = Field(default_factory=list)


class PageEvidence(EvidenceModel):
    """One captured page and its pre-interaction browser evidence."""

    url: str
    http_status: int | None = None
    title: str | None = None
    consent_state: Literal["none"] = "none"
    visible_text: str = ""
    forms: list[FormEvidence] = Field(default_factory=list)
    requests: list[RequestRecord] = Field(default_factory=list)
    cookies: list[CookieRecord] = Field(default_factory=list)
    footer_links: list[str] = Field(default_factory=list)
    # Links in the page header / main navigation: a privacy link is sometimes only there.
    header_links: list[str] = Field(default_factory=list)
    banner: BannerEvidence = Field(default_factory=BannerEvidence)
    # Set when the page could not be read (it hung, crashed or returned odd data). Checks
    # must treat such a page as "not checked", not as "no forms, no trackers".
    capture_error: str | None = None
    # Set with `capture_error` when the page was not the real site (scanner/blocking.py):
    # "refused", "rate_limited", "challenge", "not_found", "server_error", "load_failed" or
    # "empty". The pipeline uses it to tell "this site blocks automated checks" apart.
    block_reason: str | None = None


class SiteEvidence(EvidenceModel):
    """Raw evidence from all pages the crawler managed to capture for one site."""

    origin: str
    pages: list[PageEvidence] = Field(default_factory=list)
    pages_found: int = 0
    partial: bool = False
    # Same-site links that answered with an error (url -> HTTP status), from the crawler.
    error_pages: dict[str, int] = Field(default_factory=dict)


class FieldAnnotation(EvidenceModel):
    """Optional AI judgement about a field; no check needs an AI client to read it."""

    field_name: str
    is_personal_data: bool | None = None
    # A government or bank identifier the keyword rules didn't recognise (e.g. "Voter ID").
    is_sensitive_id: bool | None = None
    reasoning: str | None = None


class NoticeAnnotation(EvidenceModel):
    """Optional AI judgement about notice contents, kept separate from captured text."""

    complete: bool | None = None
    missing_items: list[str] = Field(default_factory=list)
    # Does the notice tell people how to withdraw consent (C07) / what tracking tools collect
    # and why (C12)? None when the AI wasn't asked or couldn't tell.
    explains_withdrawal: bool | None = None
    explains_tracking: bool | None = None
    # Short passages copied word for word from the notice that support the judgement.
    quotes: list[str] = Field(default_factory=list)
    reasoning: str | None = None


class EnrichedSiteEvidence(EvidenceModel):
    """Raw site evidence plus optional AI notes; every annotation may be absent in v1."""

    evidence: SiteEvidence
    field_annotations: list[FieldAnnotation] | None = None
    notice_annotation: NoticeAnnotation | None = None
