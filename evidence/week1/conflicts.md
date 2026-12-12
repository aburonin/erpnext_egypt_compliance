# Week 1 — New-Corp bench conflicts

## Install and baseline

- Isolated bench: `CAB_PREFIX=eic`, Docker `new-corp-erpnext-ci:v16.54.0-r2`, Frappe 16.55.2, ERPNext 16.54.0, Egypt Accounting private-repo pin `13866b16ca0985298ec2a580b6a87e5d7bef6961`. Disk was above the 8 GB floor. No ETA keys or live ETA calls.
- The bench script copies checkouts before `bench get-app`. A linked-worktree `.git` pointer is not usable inside the container; self-contained builder checkouts at the specified paths worked. An initial premature fork install overlapped HRMS installation and produced a transient Python import error. Recreated only the `eic-*` bench, waited for `up` to finish, then successfully ran `bench get-app`, `install-app` and `migrate` on the full New-Corp app set. CI explicitly installs ETA immediately after `egypt_accounting`.
- Pydantic **2.12.5** was already in r2; `pyproject.toml` requires `>=2,<3`. No missing dependency on the bench. The JSON download relied on an override calling deprecated `.dict()`; it now uses v2 `model_dump_json` with the same omitted-field behavior.
- Unmodified fork (`b76069c`): bench app suite **4 passed**; pytest **25 passed, 3 failed** (`test_eta_round` expected the old precision default; both `test_get_net_total_amount` inputs lacked the `currency` field and asserted an older calculation). The test fixtures now exercise current rounding/currency behavior; totals code was not changed for these failures. Current fork tests **55 pytest + 4 Frappe passed**.
- First Listing Tracker run with unmodified ETA and the bench script's extra `corporate_affairs` app: **532 integration tests reported, 5 failures, 1 setup error, 1 skip**; **385 unspecified-category, 1 skip**. The five sign-in/tile failures assumed Corporate Affairs was not installed. Removed the extra app from `ca.localhost` for New-Corp CI-equivalent tests. The setup error was a real ETA clash: `TestExactExistingConversion` could not insert its Egyptian Company because `eta_default_activity_code` was mandatory. That and ETA tax-row fields now remain optional for local-only companies; the ETA submit validator enforces schema data for configured companies.
- New-Corp CI does not run a separate Egypt Accounting suite. As an extra bench check, broad `run-tests --app egypt_accounting` failed during test discovery in `test_loans.py` (`frappe.utils` had no `add_days`), then the runner's error cleanup reported missing `frappe.cache`. This was on the unmodified ETA base. Neither pinned Egypt Accounting nor New-Corp's access rules were changed to make its tests pass.

## Effective hooks

| Seam | What was loaded | Resolution |
|---|---|---|
| Sales Invoice class | Egypt Accounting `TreasurySalesInvoice` only | No competing ETA class override. |
| POS Invoice class | Egypt Accounting `TreasuryPOSInvoice` only | No competing ETA class override; POS behavior otherwise out of scope. |
| Sales Invoice `before_submit` | Egypt Accounting installment and posting-period guards, then ETA `validate_eta_before_submit` | ETA remains on the final submit hook. |
| Sales Invoice `before_insert` | Egypt Accounting installment and amendment guards, then ETA copy cleanup | The cleanup runs only for new amendments/returns. |
| POS Invoice `before_submit` | Egypt Accounting posting-period guard | No ETA POS submit hook was added. |
| Sales/POS query and document permission hooks | Egypt Accounting treasury visibility only | ETA explicitly uses permission-aware list and document read; mutation endpoints additionally need write. Egypt Accounting's document hook intentionally restricts read, not write. Raw report SQL and signer writes that bypassed this are gone. See [`permissions-mutation.md`](permissions-mutation.md). |
| New-Corp managed-role guards | Egypt Accounting's legacy treasury test fixture adds roles after user creation; New-Corp correctly rejected the direct write | The E2E test assigns fixture roles through the scoped access-engine context only during setup. Nothing is bypassed during the approval, invoice read/write or sending assertions. |

## Approval and remaining questions

- Accounting Approval's reference guide is `docs/ACCOUNTING-CYCLE.md` in the pinned private `new-erp` revision, not in New-Corp's root docs. Entry and Audit keep the source draft; Senior's Finalize submits it. No earlier ETA warning was added: the normal audited flow can reach the existing final check. Open question for pilot feedback: is an Auditor-stage advisory useful enough to avoid sending invoices back for corrections?
- The New-Corp E2E passed on `ca.localhost`: actual Entry → Audit → Senior workflow; the ETA validator ran once on Finalize, never earlier; no signature or queue before approval; read/query hooks hid a treasury-tagged invoice; a permitted signer could then get the unsigned JSON and post the mock signature. The captured job requested enqueue-after-commit, and invoking that exact job hit only the patched HTTP transport. The mock checked the wire timestamp, issuer/receiver addresses, EGS code, 100 EGP net, 14 EGP VAT, 114 EGP total and the signature, then returned HTTP 202. The invoice stored the returned UUID and submission ID with status `Submitted`. ERPNext's lowercase country codes are normalized to `EG` in the ETA JSON.
- The E2E fixture uses an ordinary business customer with a primary billing address. Axentor's pre-existing no-primary-address path raised `UnboundLocalError` in the test with an incomplete customer. Record it for the deferred address work; Week 1 does not alter fallback receiver payloads.
- Access-area design (including signer-user provisioning, ETA workspace/group access and how roles should be assigned in production) is not changed. No external signer, real ETA round trip or POS-receipt acceptance was attempted.
