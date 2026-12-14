**Re-audit of PR #2 (aburonin/erpnext_egypt_compliance), blocker B1: APPROVE**

**Summary.** B1 is fixed. I reviewed `git diff 78ba586..3fb8b8c` (commits e647b61 and 3fb8b8c) in `worktrees/ei-week2-fork`. HEAD is `3fb8b8c`. I found no new issues: 0 Critical, 0 High, 0 Medium, 0 Low. The only code changes are one line in `hooks.py` and one new test file.

**What changed** (from `git diff --stat`):
- `erpnext_egypt_compliance/hooks.py`: +1 line, `"Sales Invoice-eta_signed_at",` added right after `"Sales Invoice-eta_signature",` at around line 115. That is the fix the audit asked for.
- `tests/test_custom_field_fixtures.py`: new, 16 lines.
- `progress.md`: +14 lines. `evidence/week2/batch-fixes.md`: +9 lines.
- No other code changed. `scheduler_events`, `main.py`, `eta_signer.py` and the fixtures are untouched.

**Script check** (`ast.literal_eval` on `hooks.fixtures`, compared with `fixtures/custom_field.json`):
- The fixture has 56 names and the filter has 60, with no duplicates.
- **Names in the fixture but missing from the filter: none.** At `78ba586` this list was `['Sales Invoice-eta_signed_at']`.
- Four names are only in the filter: `Sales Invoice Item-eta_code_type`, `Sales Invoice Item-eta_item_code`, `Sales Invoice Item-eta_uom` and `Sales Taxes and Charges-disable_eta`. This predates the PR and does no harm: exporting with these names just produces no records for them. Not a finding.

**New test.** It loads every `name` in `custom_field.json`, takes the Custom Field `("name", "in")` filter from `hooks.fixtures`, and asserts that no fixture name is missing from it. It does not need Frappe, because `hooks.py` imports only `__version__`.

**Tests run**, in a `git archive` copy under `/tmp/b1re`, never in the repo:
- Command: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. uv run --offline --no-project --with pytest python -m pytest -q -p no:cacheprovider --noconftest tests/test_custom_field_fixtures.py`
- At `3fb8b8c`: **1 passed**.
- With the `eta_signed_at` line removed from `hooks.py`: **1 failed**, `AssertionError: Custom Field names missing from the hooks export filter: ['Sales Invoice-eta_signed_at']`. So the test catches the regression.

**Docs.** `progress.md` records B1 as fixed, linked to its evidence. It lists N1–N5 and I1–I5 as "not fixed in PR #2", one line each, and the wording matches the audit's items. `batch-fixes.md` has a "PR #2 audit fix (B1)" section that describes the same mutation check.

**Checked and OK:**
- The fix sits next to `eta_signature`, which is where the audit recommended.
- The test's `next(...)` lookup works with the current structure of `hooks.fixtures`.
- The PR made no changes outside its scope.

**Could not verify** (all of these need a disposable bench):
- The claimed 70-test pytest run and the 6-test `bench run-tests` run on a fresh bench.
- An actual `bench export-fixtures` round trip showing the field is kept.
- The Chromium smoke check and the Ruff counts, which I took from the evidence file and did not re-run.

**Not in scope:** N1–N5 and I1–I5 are still open by design and not blocking.

**Verdict: APPROVE.** The one blocking item, B1, is fixed with the smallest correct change. The new regression test passes with the fix and fails without it, and nothing else in the code changed.