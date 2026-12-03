"""
C11: personal data is sent securely.

Big picture: a form that collects personal data must send it encrypted (HTTPS). Two ways
it can go wrong: the page with the form was loaded over plain http://, or the form's
action sends the data to an http:// address. Either way, anyone on the network path can
read what the visitor typed.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C11.

Input:  EnrichedSiteEvidence (page URLs, form actions, form fields)
Output: one Finding per insecure page or form, or one site-wide pass
"""

from typing import ClassVar

from adrian.checks.base import (
    CheckMeta,
    Finding,
    Result,
    Severity,
    checked_pages,
    finding_for,
    register,
)
from adrian.checks.links import is_insecure, path_of
from adrian.checks.personal_data import personal_fields
from adrian.scanner.evidence import EnrichedSiteEvidence


@register
class SentSecurely:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C11",
        title="Data is sent securely",
        problem_title="Personal data is sent without encryption",
        what_we_check="Forms that collect personal data use HTTPS end to end.",
        certainty="deterministic",
        severity=Severity.CRITICAL,
        legal_basis="Act s.8(5); Rules r.6(1)(a)",
        fix_group="security",
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        findings = []
        for page in checked_pages(site):
            data_forms = [form for form in page.forms if personal_fields(form)]
            if not data_forms:
                continue
            if is_insecure(page.url):
                findings.append(
                    finding_for(
                        self.meta,
                        Result.FAIL,
                        summary="This page asks for personal data but isn't secured (no padlock "
                        "in the browser), so others on the network could read what visitors type.",
                        fix="Ask your developer or hosting provider to turn on HTTPS for the "
                        "whole site and send http:// visitors to https://.",
                        page_url=page.url,
                        identity=("page-over-http",),
                    )
                )
            for form in data_forms:
                if is_insecure(form.action):
                    findings.append(
                        finding_for(
                            self.meta,
                            Result.FAIL,
                            summary="A form on this page sends what visitors type to an address "
                            f"that isn't secured ({form.action}).",
                            fix="Ask your developer to make this form send to a secure https:// "
                            "address.",
                            page_url=page.url,
                            evidence={"form_action": form.action},
                            identity=("form-action-http", path_of(form.action)),
                        )
                    )
        return findings or [
            finding_for(
                self.meta,
                Result.PASS,
                summary="Every form that asks for personal data uses HTTPS.",
                fix="",
            )
        ]
