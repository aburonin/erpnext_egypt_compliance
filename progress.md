# Auty e-invoicing — week 1

- Done: installed with New-Corp on the isolated `eic` bench; gated signing/sending on final approval; protected all whitelisted methods and report rows; reset copied ETA submission fields; quieted unconfigured companies.
- Before the audit fixes: 55 fork pytest tests, 4 Frappe app tests, two expected mutation failures, and the New-Corp Entry → Audit → Senior → signing → mock HTTP 202 acceptance test. Details: [conflicts](evidence/week1/conflicts.md) and [permissions](evidence/week1/permissions-mutation.md). Those results do not cover the current head.
- Handoff: New-Corp PR pins this fork head and carries the E2E test. The PRs are for review only. Hosted CI is blocked until the runner can load r3. The separate Egypt Accounting suite has a baseline discovery issue not run by New-Corp CI. Week 2 requires the owner's ETA test credentials and signing token.

## Audit fixes and follow-ups

- B2, B3 and N1/N3–N5: fixes and regression tests committed. Tests not rerun: Frappe is unavailable without the bench and this audit pass must not start a bench or image build.
- N4: hourly retries cover today's posting date and the two previous calendar days, starting no earlier than the connector's signature start date. The scheduler retains the per-run batch size and delay. This is a local retry bound, not a legal deadline.
- N2: protect ETA state fields on normal Sales Invoice saves and update-after-submit API calls. A UI or fixture-only change is insufficient; verify the server-side protection against authorized ETA writers and copy paths on a bench.
- N6: rerun the fork suite and permission mutations at the exact audit-fixed head; record counts and SHA.
- N7: after the fork PR merges, pin the merge commit on `auty/version-16` and rebuild the New-Corp CI image (r4).
- N8: week-2 schema work: reconcile line and document discounts; include the original ETA UUID in credit-note references; match credit-note download and send payloads; handle Cairo DST transition times.
- N9: avoid loading each visible invoice individually in the signer poll and status report without weakening treasury checks.
- N10: map Pydantic v2 missing/type/pattern/value errors to useful submit validation messages.
