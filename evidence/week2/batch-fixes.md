# Week 2 — ETA batch validation

Tested fork commit `5345ac20d74298fe18aea0cf9dfb02481763122d`, tree `dce0b10853d2ffb05b7fedde70e7cfc6ab85ef53` (checked out and verified in the bench). The subsequent evidence commit changes only Markdown.

| Finding | Commit | Verification |
|---|---|---|
| F2 | `00c5b56` | A failed JSON build logs the invoice and the next invoice is sent. After migrate, the overdue check is registered as `Daily Long`. A disposable MariaDB smoke check produced one real Error Log for the expired signed invoice, excluding the window boundary, a draft, an unsigned invoice, and one with an ETA submission ID. No ETA call was made. |
| F3 | `a7ff1c2` | Signing stores `eta_signed_at` alongside the signature before enqueueing. Upgrading the existing site via `bench --site ca.localhost migrate` added the `Datetime` column and the Frappe test verified read-only/no-copy metadata. The real DB query leaves room for older/legacy retries when a recent Live invoice sorts earlier, excludes one already sent, and retains Batch and Manual behavior. Copies clear the signing timestamp. |
| F4(a), F4(b) note | `5345ac2` | Corrected which mutants were run on N6. F4(b) was already resolved: the fresh r3 was pinned at `a656f0b` and CI asserted it; the local image checkout also reported that pin before the fork update. |

## Full fork tests and checks

- Used a disposable `eic2-*` bench with `new-corp-erpnext-ci:v16.54.0-r3` (`sha256:6f91afa5e8e53ec7e73722292f61b68bf3d67927687e1d56ad4a9df45e49b0f8`), Frappe 16.55.2, ERPNext 16.54.0, Pydantic 2.12.5. Installed the pinned app before updating its checkout and running migrate. The site included ERPNext, HRMS and Egypt Accounting.
- From bench `sites/`, wrote `ca.localhost` to `currentsite.txt` and ran `../env/bin/python -m pytest -q ../apps/erpnext_egypt_compliance/tests --sites-path=. --test-site=ca.localhost`: **69 passed**. `bench --site ca.localhost run-tests --app erpnext_egypt_compliance`: **6 passed**.
- English Chromium: Administrator login and Sales Invoice list rendered after local desk bootstrap and app asset linking. No shared review site was changed.
- Changed/new tests passed Ruff. Full-repo Ruff reported the same 782 existing diagnostics at the week-1 base and tested head (matched ignoring line/column shifts). `python -m compileall -q erpnext_egypt_compliance tests` and `git diff --check f4ceb80..HEAD` passed. There is no configured fork type-check target.

## Mutation proof

Each trial changed only `main.py` inside the disposable bench. The installed checkout was restored between trials and after the second trial; neither mutant entered the branch.

| Reverted behavior | Targeted test | Result |
|---|---|---|
| F2: restored unguarded `get_invoice_asjson` inside the loop | `test_get_batch_invoices_logs_json_failure_and_sends_next_invoice` (pytest `-k logs_json_failure`) | Exit 1: 1 failed, 4 deselected. Sender expected once with `GOOD`, called zero times. |
| F3: removed the Live retry filter from the Sales Invoice query | `test_get_batch_invoices_applies_live_signature_cutoff_before_batch_limit` (Frappe `--module erpnext_egypt_compliance.erpnext_eta.test_batch_submission --test ...`) | Exit 1: 1 failed. Live retried `recent` and `one-hour-old` instead of `one-hour-old` and `legacy`. |

## Limits and cleanup

The Live cutoff protects the first hour; it does not guarantee deduplication if a Live job is still pending beyond an hour or an ETA response is lost. Legacy signed records without a timestamp remain eligible. F1, ETA preprod, New-Corp changes and image rebuilds were out of scope. Removed the four `eic2-*` containers, `eic2-net` and their three anonymous volumes; verified all were gone.
