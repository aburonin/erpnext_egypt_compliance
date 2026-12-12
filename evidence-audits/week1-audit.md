# Week 1 audit: Auty e-invoicing (read-only)

**Verdict: CHANGES REQUIRED.** 3 blocking, 10 non-blocking findings.
- Fork PR aburonin/erpnext_egypt_compliance#1 @ `12d6096` (base `auty/version-16` `121d18a`). New-Corp PR aburonin/New-Corp#134 (draft) @ `9648de3`.
- (1) #126: all 17 whitelisted methods now go through `get_permitted_invoice` (doc `check_permission("read")` + write where it mutates) or `only_for(ETA Manager, System Manager)` + doc write. The signer list and status report use `get_list` + per-doc `has_permission`. The raw SQL and the `get_list("ETA Connector")` leak are gone. Gap: ETA **cancel** needs only invoice write (B2).
- (2) Gating holds. Signer list/fetch/sign, manual send, live job and batch job all require docstatus 1 (+ signature for sending). `before_submit` fires at Senior Finalize. The E2E asserts this.
- (3) #105: all 9 Sales Invoice ETA custom fields are reset. The hook also wipes the ETA "more details" table (PO, SO, delivery and bank data) and makes it `no_copy`, which changes Duplicate. That was not asked for (B3).
- (4) An empty activity code is still blocked for ETA companies by the `Invoice` root validator. An empty-string tax type is not (N1).
- (5) The Pydantic v2 export keeps its shape. 14% VAT totals and tax types are correct for the week-1 case. There are pre-existing discount, credit-note and DST schema defects (N8).
- (6) The pin is an exact 40-hex commit, installed after `egypt_accounting`, with an apps.txt and rev-parse assertion. The E2E runs the real Entry→Audit→Senior chain against a patched `requests.Session.request` (no network). It fails if the docstatus gating is removed. **Hosted CI is red** (image r3 not on the runner) (B1).
- (7) The mutation evidence matches the code and tests. The test runs were recorded at `5c1b27d`, not at head (N6).
- Static review only: frappe is not installable locally, and the brief forbids starting a bench or docker (docker disk is 8.9 GB free). No code or branches were changed.
- Next: fix B2 and B3 (or get owner sign-off on B3), load r3 on the runner and get #134 green, then re-review.

---

## Blocking

### B1: New-Corp #134 CI is red, so the E2E has never run in hosted CI
- `.github/workflows/erpnext-ci.yml:95` (`CI_IMAGE: new-corp-erpnext-ci:v16.54.0-r3`). Run 48986542211: `erpnext-integration` and `law-office-integration` failed with "Docker image new-corp-erpnext-ci:v16.54.0-r3 does not exist on this runner host (ZGrenga)". `integration-tests` failed as a result. Only `fast-checks` and `frontend-checks` passed.
- The brief requires CI to be green, and BUILDER DoD step 2 is not met for #134. The PR body says this openly (runner hit the 8 GiB Docker floor).
- **Fix:** free runner disk, then build or `docker load` r3 on the runner host. Re-run the workflow and attach the run URL with `test_eta_einvoice_approval` in the listing_tracker run output. Do not un-draft before that.

### B2: ETA cancellation is gated only by invoice *write* (#126 admin action / approval bypass)
- `erpnext_egypt_compliance/erpnext_eta/main.py:149-162`, `cancel_eta_invoice`. It calls `get_permitted_invoice(docname, permission="write")` and then cancels the document at the Tax Authority.
- In Egypt Accounting, Entry users hold Sales Invoice write (they create the drafts). That lets an entry clerk cancel a Valid e-invoice at ETA. This is a tax-legal act with no approval step and no local cancel. There is also no check that the invoice is submitted (`docstatus == 1`) or that `eta_uuid` is set. The permission test (`tests/test_invoice_permissions.py:24`) locks in "write" as sufficient.
- **Fix:** require `check_permission("cancel")` on the invoice, or `frappe.only_for(("ETA Manager", "Accounts Manager", "System Manager"))`; the owner picks which. Also throw unless `docstatus == 1` and `eta_uuid`. Update the parametrized test to expect the new guard, and add a mutation line to `evidence/week1/permissions-mutation.md`.

### B3: #105 fix goes beyond its scope: it wipes the ETA "more details" table on amend/return and disables copying it on Duplicate
- `erpnext_egypt_compliance/erpnext_eta/invoice_copy.py:22` (`doc.set("custom_eta_more_details", [])`) and `erpnext_egypt_compliance/fixtures/custom_field.json:2889` (`no_copy` 0→1).
- That table holds commercial data, not submission state: PO and SO reference/description, proforma number, delivery and bank account (`einvoice_schema.py:336-342`). An amendment corrects the same transaction, so dropping the PO and bank details changes what is sent to ETA. `no_copy=1` also changes the ordinary Duplicate action.
- Issue #105 and the brief ask only for the submission fields (uuid, long id, submission id, status, signature…). Per the brief this is an owner decision ("report-and-stop").
- **Fix:** revert the `no_copy` change and remove line 22. Keep resetting `ETA_SUBMISSION_FIELDS` (+ `eta_exchange_rate`). Alternatively get explicit owner approval and record it in the PR body. Adjust `tests/test_invoice_copy.py` to match.

## Non-blocking

- **N1 (medium), empty tax type not blocked for ETA companies.** `custom_field.json:450,678` drop `reqd` on `Sales Taxes and Charges-eta_tax_type/sub_type`, while `TaxableItem` (`einvoice_schema.py:39-43`) has no `validate_mandatories` root validator. `None` fails the pydantic type check, but `""` passes and would reach ETA after the final approval. The activity code is safe because `Invoice.validate_mandatories` strips and rejects empty values (`einvoice_schema.py:307,762-779`). **Fix:** add the same `@root_validator(pre=True) validate_mandatories` to `TaxableItem` and `TaxTotals`. Add a test that an ETA-configured company with an empty activity code or empty tax type is rejected by `validate_eta_before_submit`. Today the only "configured" test mocks a generic error (`tests/test_pre_validation.py:28-53`).
- **N2 (medium, pre-existing), ETA state fields are writable via the standard API.** `eta_signature`, `eta_status`, `eta_uuid` and related fields are `allow_on_submit=1` and only UI `read_only` (`custom_field.json:2660,2831,3116`). Any user with Sales Invoice write can `frappe.client.set_value` them on a submitted invoice, bypassing `set_invoice_signature` checks or faking `Valid`. Sending still requires docstatus 1, so final-approval gating is intact. **Fix (week 2):** add a `validate`/`before_update_after_submit` hook that rejects changes to these fields unless an internal flag (`frappe.flags.eta_internal_update`) is set by the app's own writers.
- **N3 (low-medium), re-signing an already-submitted invoice re-enqueues a Live submission.** `eta_signer.py:47-63` does not check `eta_uuid`/`eta_status`. In Live mode a second `set_invoice_signature` call enqueues `autosubmit_eta_live_submission` again. **Fix:** throw if `eta_uuid` or `eta_status` is set (resubmission stays available through `submit_eta_invoice` with a reason).
- **N4 (medium, approval-chain fit, pre-existing).** `main.py:67`: the batch job only picks invoices with `posting_date == today`. If a draft is approved and signed on a later day, Batch mode never sends it automatically; Live mode (used in the E2E) is unaffected. Also consider ETA's submission window versus approval delays. **Action:** record as an open question for week 2. Either use `posting_date >= signature_start_date` with a bounded look-back, or confirm that Egypt Accounting resets `posting_date` at Finalize.
- **N5 (low), test gap for the hourly batch gating.** No test fails if `["docstatus", "=", 1]` (`main.py:64`) is removed from `get_batch_invoices`. `tests/test_unconfigured_company.py:30-42` checks only the company filter, and the E2E uses Live mode. **Fix:** assert that filter in `test_eta_jobs_limit_sales_invoice_queries_to_connector_company`.
- **N6 (low), evidence vs head.** `evidence/week1/permissions-mutation.md:3` reports the 55 passing tests at `5c1b27d`. Commit `89a0211` (country-code upper-casing, `einvoice_schema.py:446,514`) landed afterwards, and no test run at `12d6096` is recorded. The fork PR has no CI checks at all. The mutation claims do match the code: deleting `check_permission("read")` makes `test_eta_log_cannot_refresh_documents_hidden_from_administrator_role` see `write` first; `if True:` in `get_visible_sales_invoices` leaks the `DENIED-BY-DOCUMENT` row. **Fix:** re-run the pytest suite at the head and record the counts and SHA.
- **N7 (low), pin ref.** `ci/erpnext-ci-image.version`: `EGYPT_COMPLIANCE_REF=auty/week1-fixes`. After the fork PR merges, re-pin to the merge commit on `auty/version-16` and rebuild the image (r4) so the pinned commit does not live only on a feature branch.
- **N8 (medium, pre-existing ETA v1.0 schema defects, outside the week-1 happy path).**
  - (a) `einvoice_schema.py:375` sets `totalItemsDiscountAmount = total_discount_amount` while every line has `itemsDiscount=0` (`:712`), so discounted invoices will fail ETA total checks.
  - (b) Credit notes (`documentType "C"`) send no `references` to the original UUID, which ETA requires.
  - (c) `_abs_values` is applied only on the `as_dict` path (`:380-382`), so the downloaded JSON of a credit note differs from what is sent.
  - (d) `utils.py:26` uses `localize(is_dst=None)`, which raises on Egypt DST transitions.
  - **Action:** create week-2 tickets. None of these affect the 14% VAT service invoice, which the E2E verifies (net 100, T1/V009 14, total 114, uppercase `EG`, version 1.0 with signature).
- **N9 (low), cost.** `invoice_permissions.py:17-20` runs `get_list(limit=0)` and then `get_doc` per row. The signer poll and the status report load every submitted invoice in range. **Fix:** load documents only when the doctype has a controller `has_permission` hook, or batch the fields. Acceptable for the pilot.
- **N10 (low, pre-existing).** `pre_validation.py:78-80` matches pydantic v1 error types (`value_error.missing`), so under v2 every error falls through to the generic message. **Fix:** map the v2 types (`missing`, `string_type`, `string_pattern_mismatch`, `value_error`).

## Checks that passed (evidence)
- Whitelist inventory (17): `main.py` ×6, `eta_signer.py` ×3, `ereceipt_schema.py` ×4 (`build_erceipt_json`, `download_ereceipt_json`, `submit_ereceipt`, `fetch_ereceipt_status`), `ETALog` ×3, `ETAPOSConnector.refresh_eta_token`. Each one has a guard, and the 18 parametrized tests cover them.
- `ignore_permissions` is used only for the internal ETA Log insert (`einvoice_logging_utils.py:33`) and the token-refresh saves (`eta_connector.py:81`, `eta_pos_connector.py:102`). Neither returns data to the caller. The connector lookup uses `frappe.db.get_value` internally, and no endpoint returns the connector.
- Treasury visibility: `get_permitted_invoice` always checks **read** (Egypt Accounting's document hook), plus write for mutations. The signer list and report use the permission-aware `get_list` plus per-doc `has_permission`. The E2E hides a treasury-tagged invoice from `U_NONE` across the list, fetch, sign and report paths.
- Gating: `require_submitted_invoice` / `require_signed_invoice` (`utils.py`) are used in the signer fetch and sign paths, manual send and the live job. The batch query uses docstatus 1 plus a signature. The old `all_docstatus` connector flag is ignored. The E2E asserts that `pre_validation.get_invoice_asjson` is not called after Entry or Audit, is called exactly once on Finalize, and that nothing is enqueued or sent before signing.
- Unconfigured companies: the hourly jobs, signer list and `before_submit` return early when no default connector exists. The ETA job queries are now limited to the connector's company.
- New-Corp pin: `Dockerfile` ARG equals the version file (`12d60966…c488cb`) and is verified with `rev-parse` both at build time and in CI. `sed` places it right after `egypt_accounting` in `apps.txt`. The `install-app` loop follows the same order. The fast-check validates the 40-hex commit. The image assertion requires pydantic 2.

## Method
Fresh blob-less clone of the fork under `/tmp/audit-w1/fork` (detached at `12d6096`), `git diff origin/auty/version-16...HEAD`, `gh pr diff 134`, the workflow at `9648de3` via `gh api`, and `gh run view 48986542211 --log-failed`. No bench or docker was started. The tests were not executed (frappe is not available outside the bench).
