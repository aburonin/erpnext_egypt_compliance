# Auty e-invoicing — week 1

- Done: installed with New-Corp on the isolated `eic` bench; gated signing/sending on final approval; protected all whitelisted methods and report rows; reset copied ETA submission fields; quieted unconfigured companies.
- Verified: 55 fork pytest tests, 4 Frappe app tests, two expected mutation failures, and the New-Corp Entry → Audit → Senior → signing → mock HTTP 202 acceptance test. Details: [conflicts](evidence/week1/conflicts.md) and [permissions](evidence/week1/permissions-mutation.md).
- Handoff: New-Corp PR pins this fork head and carries the E2E test. The PRs are for review only. See the New-Corp PR for the full CI results; the separate Egypt Accounting suite has a baseline discovery issue not run by New-Corp CI. Week 2 requires the owner's ETA test credentials and signing token.
