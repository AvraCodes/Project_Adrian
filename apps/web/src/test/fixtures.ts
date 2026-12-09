/**
 * Sample API answers for component tests, shaped like what the API returns for the
 * bad-shop fixture site. They are typed with the generated API types, so if an API shape
 * changes, `pnpm typecheck` points at these files too.
 */
import type { DiffOut, FindingOut, MonitorOut, ReportOut, ScanOut } from "@/lib/api";

export const scan: ScanOut = {
  id: "11111111-1111-1111-1111-111111111111",
  site_id: "22222222-2222-2222-2222-222222222222",
  origin: "https://bad-shop.example.in",
  status: "done",
  trigger: "manual",
  ruleset_version: "2026.12.7",
  pages_found: 6,
  pages_scanned: 6,
  score: 22,
  error: null,
  created_at: "2026-12-04T09:00:00Z",
  started_at: "2026-12-04T09:00:05Z",
  finished_at: "2026-12-04T09:01:02Z",
  reused: false,
  recent_pages: [],
  page_notes: [],
};

export function finding(overrides: Partial<FindingOut> = {}): FindingOut {
  return {
    id: 1,
    check_id: "C05",
    result: "fail",
    severity: "critical",
    title: "Trackers load before consent",
    summary: "Meta Pixel loaded before the visitor chose anything on the cookie banner.",
    fix: "Load tracking scripts only after the visitor accepts.",
    page_url: "https://bad-shop.example.in/",
    evidence: {},
    fingerprint: "c05-meta",
    review_question: null,
    legal_basis: "Act s.6(1)",
    fix_group: "consent_banner",
    screenshot_url: null,
    ...overrides,
  };
}

export const report: ReportOut = {
  scan,
  findings: [
    finding(),
    finding({
      id: 2,
      check_id: "C09",
      result: "needs_review",
      severity: "high",
      title: "Children's data without a parent's consent",
      summary: "This form may collect a child's data.",
      fingerprint: "c09-form",
      review_question: "Can children use this form?",
    }),
    finding({
      id: 3,
      check_id: "C08",
      result: "pass",
      severity: "medium",
      title: "Grievance contact is published",
      fingerprint: "c08",
    }),
  ],
  pages: [
    { url: "https://bad-shop.example.in/", http_status: 200, title: "Home", screenshot_url: null, capture_error: null },
    { url: "https://bad-shop.example.in/blog", http_status: null, title: null, screenshot_url: null, capture_error: "page did not respond in time" },
  ],
  score_deductions: [
    { check_id: "C05", title: "Trackers load before consent", result: "fail", points: 20, pages: 1 },
  ],
  checks_not_run: [],
  notice_draft: "# Privacy notice\n\nWe collect your name and email to deliver orders.",
  duties_apply_from: "May 2027",
  disclaimer: "Adrian finds compliance gaps. It is not legal advice.",
};

export const monitor: MonitorOut = {
  id: "33333333-3333-3333-3333-333333333333",
  site_id: scan.site_id,
  origin: scan.origin,
  verified: false,
  verified_at: null,
  rescan_every_hours: 168,
  verification: {
    meta_tag: '<meta name="adrian-verification" content="tok">',
    dns_txt_name: "bad-shop.example.in",
    dns_txt_value: "adrian-verification=tok",
  },
  verification_message: null,
  recent_scans: [scan],
};

export const diff: DiffOut = {
  from_scan: { ...scan, id: "44444444-4444-4444-4444-444444444444", finished_at: "2026-11-27T09:01:00Z" },
  to_scan: scan,
  new: [finding()],
  fixed: [finding({ id: 9, check_id: "C01", title: "Notice link missing from the footer", fingerprint: "c01" })],
  not_rechecked: [finding({ id: 10, check_id: "C03", title: "Form collects data without a notice", fingerprint: "c03" })],
  unchanged: [],
  ruleset_changed: false,
};
