# Week 2 audit: ETA batch fixes (PR aburonin/erpnext_egypt_compliance#2)

- **Scope:** branch `auty/week2-batch-fixes` at head `78ba586`, base `auty/version-16` at `f4ceb80`. Diff: `git diff f4ceb80...HEAD`, 12 files, +304/−11.
- **Spec:** `week1-reaudit.md` F2, F3 and F4(a), plus the Director's decision: one read-only, `no_copy` Datetime field `eta_signed_at`, set together with `eta_signature`. Legacy signed rows with no timestamp stay eligible for the batch. F1 is out of scope.
- **Framework source checked:** Frappe 16.52.0 (`~/.pi/agent/checkpoints/stock-be-pinned-framework-source`): `database/query.py` and `utils/data.py`.
- **Verdict: CHANGES REQUIRED.** 1 blocking, 5 non-blocking, 5 info.

## Blocking

**B1. `eta_signed_at` is missing from the hooks fixture filter.** Location: `erpnext_egypt_compliance/hooks.py:96-166`. The new record is at `fixtures/custom_field.json:3137-3193`.

- **Evidence:** I compared every `name` in `custom_field.json` against the names in the `hooks.py` Custom Field `"name", "in", [...]` list. The only one missing is `['Sales Invoice-eta_signed_at']`. The PR changed only `scheduler_events` in `hooks.py`.
- **Why migrate still works today:** `sync_fixtures` imports every JSON file in the fixtures folder, whatever the filter says. That is why the bench migrate worked.
- **The risk:** `bench export-fixtures` rewrites `custom_field.json` from this filter. This repo has done that before (`5f2556f chore: export fixtures`). That run would silently delete the field from the fixture.
- **What breaks after that, on fresh installs:**
  - `set_invoice_signature` fails with an unknown column (`eta_signer.py:62`).
  - The Live batch query fails on an unknown field (`main.py:75-76`).
- **Fix:** add `"Sales Invoice-eta_signed_at",` next to `"Sales Invoice-eta_signature"` (`hooks.py:114`).

## Non-blocking

**N1. The daily check is noisy and only sits in the Error Log.** Location: `main.py:133-160`.

- **Noisy:** there is no lower date bound and no de-duplication. Every day it writes one Error Log listing the entire historical backlog again. On the first run after upgrade, that includes every legacy signed-but-unsent invoice.
- **Passive:** an Error Log is only visible to System Managers, and nobody is notified.
- **Spec:** F2 asked for a "status-report filter or daily alert". This meets it minimally.
- **Suggestion:** bound the list (count plus the first N names), or notify the ETA Manager role. Consider a lower bound such as `signature_start_date`.

**N2. Failed invoices still take up batch slots.** Location: `main.py:90`, `105-113`.

- `limit=batch_size` is applied in SQL, before the per-invoice JSON try/except. A failing invoice stays at the front of the oldest-first order. It uses one slot and writes one Error Log every hourly run, for up to 3 days (about 72 logs per invoice).
- If at least `batch_size` invoices fail (default 10), the company's batch is still fully blocked.
- This is better than before (it used to block on a single bad invoice), and it matches the prescribed fix.
- **Suggestion:** record it as a known limit, or skip invoices that already have a recent build-failure log.

**N3. The Live guard uses naive local timestamps.** Location: `eta_signer.py:62`, `main.py:75`.

- `now_datetime()` gives site-timezone time with no timezone attached (`frappe/utils/data.py:372-374`), and both sides use it. That is consistent, and it is correct when the timezone stays the same.
- When Cairo moves its clocks forward for daylight saving, a signature made just before the change becomes eligible after much less than 1 real hour.
- The evidence (`batch-fixes.md`, Limits) already says the guard does not cover Live jobs queued for longer than an hour.
- **Suggestion:** document the daylight-saving edge case, or compare in UTC.

**N4. The daily check has no error isolation per company.** Location: `main.py:135-152`.

- One exception (a connector lookup or a query) aborts the whole job, so no Error Log is written for any company.
- `autosubmit_eta_batch_process` does wrap each company. The daily check should do the same.

**N5. Unrequested change to the copy-clear list.** Location: `invoice_copy.py:8-9`.

- `eta_signature_date` and `eta_signature_time` were removed from `ETA_SUBMISSION_FIELDS`. They were never shipped as fixtures, but old code set them (`ab74395`).
- On a legacy site where they exist as custom fields, an amended invoice would now copy them.
- The impact is negligible (they are not read anywhere now), but this is outside the spec. Either keep them (harmless, because the clear loop checks `has_field`) or note the reason for removing them.

## Info

- **I1. The daily filter differs from the batch filter.** The daily check omits `eta_status = ""` (`main.py:143-150` against `84`). An invoice that has a status but no submission ID is never batched, and it only shows up in the daily check once it ages out of the window. This is acceptable: those rows are not normal.
- **I2. Not covered: ETA rejecting a whole submission.** F2 also mentioned this case, which still aborts the company's batch (`main.py:119-120`). The prescribed fix only covered building each invoice's JSON. Confirm that this case stays out of scope.
- **I3. Pre-existing bug, not changed by this PR.** `main.py:130`: `frappe.log_error("Auto Submission Error").format(str(e))` calls `.format` on an Error Log document, so this error handler itself raises.
- **I4. Fixture timestamp.** The new fixture reuses `modified: 2022-06-19…`. That is fine for an insert, but bump it if the record is edited later.
- **I5. Evidence checks.** I confirmed each of these against the repository:
  - The tested tree `dce0b10` is `5345ac2^{tree}`, and `5345ac2..78ba586` changes only Markdown.
  - The pytest count of 69 is the week-1 count of 65, plus 1 signing test, 1 JSON-failure test and 2 parametrized daily-check cases.
  - The Frappe count of 6 is the 4 UOM tests plus 2 new tests.
  - The F4(a) wording at `evidence/week1/permissions-mutation.md:32` matches what the re-audit asked for.
  - The mutation names match the test names.

## Checked and found OK

- **Per-invoice skip** (`main.py:105-114`): `continue` only affects the failing invoice. The sender gets the rest. The outer `except` still catches errors from the submission itself. Nothing is rolled back, so the Error Log and the rest of the batch are saved when the background job finishes.
- **No invoice silently lost:** the batch covers posting dates `[window_start, today]` and the daily check covers `< window_start`, using the same `get_batch_window_start` (`main.py:49-54`). They meet with no gap and no overlap, and `signature_start_date` is handled the same way in both.
- **Duplicate sends:**
  - Within one run, each name is built once.
  - An invoice that already has `eta_submission_id` is excluded (`main.py:85`; the integration test covers the "sent" case).
  - A Live job queued for longer than 1 hour can still lead to a duplicate send. That is documented and accepted.
- **Live guard query:**
  - `or_filters` is grouped as `(A OR B)` and combined with AND with the other filters (`frappe/database/query.py:529-553`).
  - `<= now - 1h` means an invoice signed exactly an hour ago is eligible. The test covers 59 minutes (excluded) and 60 minutes (included).
  - Rows with no timestamp are eligible, as the Director decided.
  - The filter is applied before `limit` (integration test with `batch_size=2`).
  - Manual mode returns early. Batch mode is unchanged.
- **Atomic signing:** the signature and timestamp are written in one `db_set` (`eta_signer.py:62`). The Live job is queued with `enqueue_after_commit=True` (`eta_signer.py:80`). The unit test checks that the `db_set` happens before the job is queued.
- **Field metadata:** Datetime, `read_only=1`, `no_copy=1`, `allow_on_submit=0` (a `db_set` from code is not blocked by this). The integration test checks the metadata and the column.
- **Field is cleared on copies:**
  - Amend and returns: the `before_insert` hook clears it. `test_invoice_copy.py` now includes `eta_signed_at` and fails if the field was not migrated.
  - Duplicate and mapper-based returns: `no_copy` covers them.
- **Scheduler:** `daily_long` is a valid event. The test asserts the entry is registered. The job is not callable over HTTP, so it is not a permissions concern (`get_all` running as the scheduler is intended).

## Tests

- **Run here:** syntax checks (`ast.parse`) on all 7 changed Python files pass. `git diff --check f4ceb80..HEAD` is clean. The fixture JSON parses (56 records).
- **Not run:** pytest and Frappe tests. Frappe is not installed in this environment (`ModuleNotFoundError`), and the reviewer rules do not allow starting a bench. The 69 + 6 passes and the two mutation runs are the PR author's claims; I checked them only against the repository, not by running them.
- **Coverage gaps:**
  - No test for the hooks fixture filter (this would have caught B1).
  - The daily check is tested only with a mocked `get_all`. The real query was only smoke-tested, according to the evidence.
  - No test that one company's error stops the daily check for all companies (N4).
  - No test of several failing invoices filling the batch limit (N2).

## Could not verify

- Real database runs of `tests/` and of `erpnext_eta/test_batch_submission.py`. A disposable bench is needed.
- Whether ETA rejects a duplicate UUID (the remaining double-send scenario). ETA preprod access is needed.
- The Error Log smoke check, migrate, and the Chromium smoke check described in `batch-fixes.md`.