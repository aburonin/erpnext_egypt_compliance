# Auty e-invoicing — week 1

- Done: installed with New-Corp on the isolated `eic` bench; gated signing/sending on final approval; protected all whitelisted methods and report rows; reset copied ETA submission fields; quieted unconfigured companies.
- Before the audit fixes: 55 fork pytest tests, 4 Frappe app tests, two expected mutation failures, and the New-Corp Entry → Audit → Senior → signing → mock HTTP 202 acceptance test. Details: [conflicts](evidence/week1/conflicts.md) and [permissions](evidence/week1/permissions-mutation.md). Those results do not cover the current head.
- Handoff: New-Corp PR pins this fork head and carries the E2E test. The PRs are for review only. Hosted CI is blocked until the runner can load r3. The separate Egypt Accounting suite has a baseline discovery issue not run by New-Corp CI. Week 2 requires the owner's ETA test credentials and signing token.

## Audit fixes and follow-ups

- B2, B3 and N1/N3–N5: fixes and regression tests committed. The separate N6 bench pass below now covers the audit-fixed source.
- N4: hourly retries cover today's posting date and the two previous calendar days, starting no earlier than the connector's signature start date. The scheduler retains the per-run batch size and delay. This is a local retry bound, not a legal deadline.
- N2: protect ETA state fields on normal Sales Invoice saves and update-after-submit API calls. A UI or fixture-only change is insufficient; verify the server-side protection against authorized ETA writers and copy paths on a bench.
- N6 done locally at fork `a656f0b8e02fbfd87419c5e282442bad04ac82cd` and New-Corp `becfb9da26c2859597a9c0a8c4b9d13d501281c3`: 65 fork pytest + 4 Frappe passed; both permission mutations failed as expected (1 failed, 20 deselected each). Listing Tracker: 918 passed, 2 existing skips, 0 failures; the offline ETA E2E passed in the full run and standalone. English Chromium smoke passed. The `eic` r2 bench was removed; no new source or test fixes, so New-Corp keeps the verified fork pin. [Validation evidence](evidence/week1/audit-rerun.md).
- B1 still blocks completion: New-Corp hosted CI requires r3 on the self-hosted runner; the prior build stopped at the disk floor before loading it. Keep PR #134 draft.
- N7: after the fork PR merges, pin the merge commit on `auty/version-16` and rebuild the New-Corp CI image (r4).
- N8: week-2 schema work: reconcile line and document discounts; include the original ETA UUID in credit-note references; match credit-note download and send payloads; handle Cairo DST transition times.
- N9: avoid loading each visible invoice individually in the signer poll and status report without weakening treasury checks.
- N10: map Pydantic v2 missing/type/pattern/value errors to useful submit validation messages.

## Week 2 — batch fixes

- F2: log and skip individual JSON build failures. A daily Error Log lists signed, locally submitted invoices without an ETA submission ID that are older than their Batch or Live connector's retry window.
- F3: signing stores `eta_signed_at` with the signature. Live's hourly retry excludes signatures less than one hour old before the batch limit is applied. Batch and Manual modes are unchanged. Legacy signatures without a timestamp remain eligible (week-1 behavior); there are no production users to backfill.
- F4(a): corrected the N6 permissions-mutation evidence to distinguish the two original mutants from the five audit mutants that were not executed.
- F4(b): already resolved. The r3 image was rebuilt fresh with fork pin `a656f0b` and CI asserted the pin. No image or New-Corp changes in week 2.
- Open/out of scope: F1 cancellation behavior (owner decision pending); no ETA preprod connection.
- Validated on an isolated r3 upgrade bench: 69 fork pytest and 6 Frappe tests passed; reverting F2 or F3 failed its targeted regression test. Migration registered the daily job and added `eta_signed_at`. English Chromium smoke passed. The bench and volumes were removed. [Week-2 evidence](evidence/week2/batch-fixes.md)
- B1: `Sales Invoice-eta_signed_at` is now included in fixture exports. A pytest regression checks that every shipped Custom Field is in the export filter. [B1 evidence](evidence/week2/batch-fixes.md#pr-2-audit-fix-b1)
- Next: review the week-2 PR without merging; F1 remains with the owner.

### Week-2 audit follow-ups (not fixed in PR #2)

- N1: The daily overdue check repeats the full historical backlog in an Error Log without notifying ETA Managers. Consider bounding or deduplicating the list and notifying the role.
- N2: JSON build failures still consume the SQL batch limit; enough failing invoices can block a company's batch and cause repeated logs.
- N3: The Live guard compares naive local timestamps, so Cairo's spring clock change can shorten the real one-hour wait. Document the limit or compare in UTC.
- N4: A per-company lookup or query error aborts the entire daily overdue check; consider isolating failures by company.
- N5: The copy-clear list no longer clears legacy `eta_signature_date` and `eta_signature_time` fields. Consider restoring them or documenting their removal.
- I1: The daily check omits the batch's empty-`eta_status` filter; abnormal rows with a status but no submission ID surface only after aging out of the window.
- I2: An ETA rejection of an entire submission still aborts the company batch, outside the per-invoice JSON fix.
- I3: The pre-existing batch exception handler calls `.format()` on the Error Log document and can itself raise.
- I4: The fixture's old `modified` timestamp is fine for inserts; bump it when editing the record later.
- I5: The audit confirmed the original tested tree, 69 pytest and 6 Frappe counts, F4(a) wording, and mutation test names. No action needed.
