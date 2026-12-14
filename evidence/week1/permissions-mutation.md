# #126 — permission mutation checks

For the repeat at audit-fixed SHA `a656f0b8e02fbfd87419c5e282442bad04ac82cd`, see the [N6 rerun](audit-rerun.md#permission-mutations-at-the-tested-sha). Results below are the earlier baseline.

Bench: `CAB_PREFIX=eic`, Frappe 16.55.2 / ERPNext 16.54.0 / Egypt Accounting pin `13866b16ca0985298ec2a580b6a87e5d7bef6961`. Unmodified fork sources through `5c1b27d`: **55 pytest tests passed**, including all 18 permission tests. No ETA HTTP was used.

Each mutant was applied to a separate `git archive HEAD` unpacked inside the `eic-bench` container, not to either working tree or the installed app. From the bench's `sites/` directory:

```sh
PYTHONPATH=/tmp/eic-mut-read ../env/bin/python -m pytest -q \
  /tmp/eic-mut-read/tests/test_invoice_permissions.py --sites-path=. --test-site=ca.localhost \
  -k cannot_refresh_documents_hidden
PYTHONPATH=/tmp/eic-mut-list ../env/bin/python -m pytest -q \
  /tmp/eic-mut-list/tests/test_invoice_permissions.py --sites-path=. --test-site=ca.localhost \
  -k filter_query_and_document_permissions
```

| Mutant in `erpnext_eta/invoice_permissions.py` | Result | Why the check matters |
|---|---|---|
| Delete `invoice.check_permission("read")` in `get_permitted_invoice` | Exit 1; `test_eta_log_cannot_refresh_documents_hidden_from_administrator_role` expected `check_permission('read')`, got `check_permission('write')` | Egypt Accounting's document hook filters read, not write; write access alone is not sufficient. |
| Replace `if invoice.has_permission("read"):` with `if True:` in `get_visible_sales_invoices` | Exit 1; `test_signer_names_and_status_report_filter_query_and_document_permissions` received extra `DENIED-BY-DOCUMENT` row | Query filtering is not a substitute for document filtering. The report uses the same helper for all aggregate rows and totals. |

Both runs: **1 failed, 17 deselected**, as expected. The installed code and both branches remained unmodified by mutations.

## Endpoint coverage

- Sales Invoice: JSON, PDF and log existence require read; status fetch, submit and cancel require read and write.
- Signer: names use Frappe's permission-aware list plus document read; direct fetch requires read; signature mutation requires read and write. All signing operations require submitted documents.
- E-receipt: build/download and status require read; submit requires read and write and the invoice's own POS Profile. Only Sales Invoice and POS Invoice are accepted by the shared document helper.
- Administrative calls: the three ETA Log refresh methods and POS token refresh require ETA Manager or System Manager, and write permission on the saved administrative document. Log refresh also checks each referenced invoice before accessing ETA.

Audit B2 regression: changing `cancel_eta_invoice` from `permission="cancel"` back to `"write"` would bypass the denial fixture in `test_invoice_endpoints_check_permission_before_processing`. The B2, N1, N3, N4 and N5 mutations were not executed on the N6 bench; only the two original mutants were re-run there.
