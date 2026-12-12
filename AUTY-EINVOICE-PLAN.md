# Auty ERP — Egyptian e-invoicing plan (draft, not approved)

Written 12 Dec 2026. Base: fork `aburonin/erpnext_egypt_compliance` of
`Axentorllc/erpnext_egypt_compliance`, branch `version-16`, release v16.1.0 (`6d4bd4d`).
Target: the New-Corp product bench (`aburonin/New-Corp`, Frappe v16.55.2, ERPNext v16.54.0,
apps: frappe erpnext hrms egypt_accounting crm telephony helpdesk insights + listing_tracker).

## 1. What the upstream app already has (read from the code, not run yet)

- Sales Invoice: checks before submit (`doc_events.before_submit`), JSON build (`einvoice_schema.py`,
  pydantic v2), send / status / cancel (`einvoice_submitter.py`, `main.py`), hourly batch send and
  status fetch, and alerts for unsigned or unsent invoices (`scheduler_events.hourly_long`).
- POS Invoice e-receipt (`ereceipt_schema.py`, `ereceipt_submitter.py`, DocType `ETA POS Connector`).
- DocTypes: ETA Settings, ETA Connector, ETA POS Connector, ETA Log (+ documents), ETA Details,
  ETA Tax Type, ETA UOM, ETA Activity Code. Role `ETA Manager`. Workspace, dashboard, status report.
- Signing: the server does not sign. A Windows program fetches invoices
  (`eta_signer.get_invoice_names_to_sign`, `get_eta_invoice_for_signer`) and posts the signature
  back (`set_invoice_signature`). The signer is a zip download; its source is not published.
- Size: about 4,400 lines of Python, 17 whitelisted methods, 2 test files (schema and pre-checks).
- Licence: `license.txt` says GPLv3; `hooks.py` says `app_license = "CC"` (metadata mismatch).

## 2. Known problems to fix (upstream, open on 12 Dec)

| Ref | Problem | Why it matters to us |
|---|---|---|
| #126 | Whitelisted ETA methods do not check the caller's permission | We sell permission control; Egypt Accounting hides invoices by treasury |
| #105 | Amended Sales Invoice carries the old ETA data | Wrong data sent to the Tax Authority |
| #106 | ETA UOM not synced with ERPNext UOM | Rejections for unmapped units |
| #77 | Return receipt v1.2 not supported | POS refunds |
| PR #123–#125 | ETA blocks companies/users that do not use e-invoicing | Many clients will not use it on every company |
| PR #79, #101, #102 | "Critical bugs in v1.5", address crash, msgprint order | Review and take what still applies |
| — | Almost no tests for send, status, cancel, signing | We need them before a pilot |

## 3. Where it meets New-Corp (must be checked on a real bench)

- **Egypt Accounting** overrides the Sales Invoice and POS Invoice classes
  (`TreasurySalesInvoice`, `TreasuryPOSInvoice`), adds invoice visibility rules
  (`permission_query_conditions`, `has_permission`) and a three-level approval workflow.
  ETA's `before_submit` and hourly jobs must work with both: send only finally approved invoices,
  and never show invoices to a user that treasury visibility hides (signer endpoints, status report).
- **New-Corp access control** (listing_tracker `security/app_access`, per-area read roles from D-split):
  decide how `ETA Manager`, the EG Compliance workspace and the signer user fit in.
- **CI image**: add the app to `ci/erpnext-ci-image.version` (REF + COMMIT), the Dockerfile and the
  `sites/apps.txt` assertion in `.github/workflows/erpnext-ci.yml`, installed after `egypt_accounting`.
- **Python dependency**: pydantic v2 must be in the image.

## 4. Plan

Each step is one pull request, built by a builder and checked by a separate auditor.
Fixes to Axentor's code go on our fork branch `auty/version-16` as small commits and are offered
upstream as PRs, so we can keep taking their releases.

| # | Step | Output | Estimate |
|---|---|---|---|
| 0 | Owner and outside work (start now) | ETA test-environment client ID/secret, signing token and certificate, EGS item codes, the build spec text | weeks (outside our control) |
| 1 | Baseline on a New-Corp bench | App installed on a copy of the CI image with Egypt Accounting; its tests and New-Corp's full suite run; written list of conflicts | 2–3 days |
| 2 | Fix known defects | #126 permission checks on all 17 methods, #105, #106, take #123–#125 and others that apply, licence metadata; a test for each | 1 week |
| 3 | New-Corp integration | Pin in CI image; approval and treasury-visibility compatibility; access-control fit; Arabic labels | 1 week |
| 4 | Tests with a fake ETA server | Send, status, cancel, rejection, retry, batch, credit note, foreign currency, discounts, e-receipt | 1–2 weeks |
| 5 | Signing decision and build | A: licence for Axentor's signer; B: our own signer (USB token, CAdES-BES); C later: central signing on the hosted server | decision + 1–2 weeks for B |
| 6 | ETA test-environment acceptance | Real round trips on the ETA preprod system with a checklist and evidence | 1 week, needs step 0 |
| 7 | E-receipt completion | POS e-receipt checked end to end; return receipt v1.2 (#77) | 1–2 weeks |
| 8 | Pilot | One client firm on live ETA keys | — |

Steps 2–4 can run partly in parallel after step 1. Total about 5–8 weeks of build time (estimate),
plus waiting time for step 0.

## 5. Decisions needed from the owner

1. **Where the Auty glue code lives:** (a) in the fork itself, (b) a small `auty_einvoice` app, or
   (c) inside New-Corp's `listing_tracker`. Recommendation: fixes in the fork; New-Corp-specific
   glue in a small `auty_einvoice` app so clients without e-invoicing leave it off.
2. **Signer:** A, B or C above. Recommendation: ask Axentor first; build B if no clear licence.
3. **Access control:** is e-invoicing its own area in New-Corp's access groups? Recommendation: yes.
4. **Rule for sending:** send after final approval only, or at submit? Recommendation: after final approval.

## 6. Not verified yet

The app has not been installed or run. Nothing here is proven against the ETA system.
Who uses Axentor's app in production is not known.
