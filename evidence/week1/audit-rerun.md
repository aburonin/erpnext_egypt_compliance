# N6 — audit-fixed week 1 validation

- Tested fork source: `a656f0b8e02fbfd87419c5e282442bad04ac82cd` (tree `f2e8275ba4f87f5d8a6d83dc6b691c88d4d60380`). Tested New-Corp: `becfb9da26c2859597a9c0a8c4b9d13d501281c3` (tree `184543b4c87a0f76e552c2444392de54aabafae4`). Both SHAs were verified inside the bench. The New-Corp Dockerfile and CI version file still pin this tested fork SHA; the subsequent fork commit records evidence only.
- Used the isolated `CAB_PREFIX=eic` bench with the existing `new-corp-erpnext-ci:v16.54.0-r2` image (ID `e182218649385b7a9a986a10d7dc2f56650e4347429d6f530175517b9689f88a`). Docker had 23G free before startup. No image build or pruning. Frappe 16.55.2, ERPNext 16.54.0, Pydantic 2.12.5.
- Used self-contained local Git clones of the two worktrees. A temporary copy of `ca_local_bench.sh` fetched the fork in place of Corporate Affairs, put it directly after `egypt_accounting` in `sites/apps.txt`, and installed in the New-Corp CI order. The site app list confirmed this order. No shared script, image or review site was changed.

| Check | Result |
|---|---|
| Fork pytest, `tests/` | **65 passed**, including 21 permission cases |
| Fork Frappe `run-tests --app erpnext_egypt_compliance` | **4 passed** |
| New-Corp Frappe `run-tests --app listing_tracker` | 535 integration (534 passed, 1 skipped) + 385 unspecified-category (384 passed, 1 skipped): **918 passed, 2 existing skips, 0 failures** |
| New-Corp targeted `--module listing_tracker.tests.test_eta_einvoice_approval` | **1 passed** (also passed in the full suite; no double counting) |
| English Chromium smoke | Administrator sign-in and Sales Invoice list rendered on eic, after local site bootstrap and asset linking |
| Static and frontend checks | Fork syntax and exact pin passed; audit regression-test Ruff passed. Changed Python paths had 41 existing Ruff diagnostics vs. 44 at `12d6096`, no new diagnostics. New-Corp fast validation, verbatim legacy source check, `npm ci`, typecheck and build passed. |

The E2E exercised Entry → Audit → Senior → signer, checked treasury visibility, and sent a signed 14% VAT service invoice to a mocked HTTP 202 endpoint. It verified the returned UUID/submission ID and `Submitted` status. No live ETA calls or credentials were used.

## Permission mutations at the tested SHA

From the bench `sites/` directory, set `currentsite.txt` to `ca.localhost` for the `pytest_frappe` site check. Before that setup, pytest stopped before assertions; the corrected runs below used the same source. Invoke the unmodified suite with `../env/bin/python -m pytest -q ../apps/erpnext_egypt_compliance/tests --sites-path=. --test-site=ca.localhost`. Each mutant used a separate `git archive HEAD` in the container and was loaded through `PYTHONPATH` as in [the original mutation procedure](permissions-mutation.md); neither changed the installed app or either branch.

| Mutant in `invoice_permissions.py` | Observed assertion |
|---|---|
| Delete `invoice.check_permission("read")` | `test_eta_log_cannot_refresh_documents_hidden_from_administrator_role`: expected `check_permission('read')`, got `check_permission('write')` |
| Replace `if invoice.has_permission("read"):` with `if True:` | `test_signer_names_and_status_report_filter_query_and_document_permissions`: got the extra `DENIED-BY-DOCUMENT` row |

Each expected failure exited 1 with **1 failed, 20 deselected**. No source or test fixes were needed.

## Limits and cleanup

- The separate Egypt Accounting suite is not a New-Corp CI job and was not rerun; its pre-existing discovery failure is in [the conflict report](conflicts.md).
- B1 remains open. [New-Corp hosted CI at `becfb9d`](https://github.com/aburonin/New-Corp/actions/runs/48990368164) passed fast/frontend, but both integration jobs stopped at the missing `v16.54.0-r3` image. The earlier build hit the runner's 8 GiB disk floor before loading that image. The r2 local run does not replace hosted CI. No merge or readiness change was made.
- Ran `CAB_PREFIX=eic ca_local_bench.sh down` and verified there were no remaining `eic-*` containers or `eic-net` network.
