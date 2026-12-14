import json
from pathlib import Path
from unittest.mock import Mock

import frappe

from erpnext_egypt_compliance.erpnext_eta import eta_signer, main, utils


def test_hourly_jobs_skip_company_without_connector(monkeypatch):
    get_all = Mock(return_value=["Unconfigured"])
    monkeypatch.setattr(frappe, "get_all", get_all)
    monkeypatch.setattr(frappe.db, "get_value", Mock(return_value=None))
    log_error, enqueue = Mock(), Mock()
    monkeypatch.setattr(frappe, "log_error", log_error)
    monkeypatch.setattr(frappe, "enqueue", enqueue)
    for job in (main.autosubmit_eta_batch_process, utils.autofetch_eta_status_process,
                utils.check_unsigned_invoices_and_notify, utils.check_not_submitted_invoices_and_notify):
        job()
    assert eta_signer.get_invoice_names_to_sign("Unconfigured") == []
    assert [call.args for call in get_all.call_args_list] == [("Company",)] * 4
    assert frappe.db.get_value.call_count == 5
    enqueue.assert_not_called()
    log_error.assert_not_called()


def test_eta_jobs_query_only_submitted_invoices_from_connector_company(monkeypatch):
    get_all = Mock(return_value=[])
    monkeypatch.setattr(frappe, "get_all", get_all)
    monkeypatch.setattr(frappe.db, "commit", Mock())
    connector = Mock(return_value=frappe._dict(submission_mode="Batch", eta_batch_size=10))
    monkeypatch.setattr(main, "get_company_eta_connector", connector)
    monkeypatch.setattr(utils, "get_company_eta_connector", connector)

    main.get_batch_invoices("ETA Co")
    utils.autofetch_eta_status("ETA Co")

    batch, status = [call.kwargs["filters"] for call in get_all.call_args_list if call.args == ("Sales Invoice",)]
    assert ["company", "=", "ETA Co"] in batch
    assert ["docstatus", "=", 1] in batch
    assert status["company"] == "ETA Co"


def test_eta_fields_do_not_make_local_companies_or_taxes_mandatory():
    fixture = Path(__file__).resolve().parents[1] / "erpnext_egypt_compliance/fixtures/custom_field.json"
    fields = {field["name"]: field for field in json.loads(fixture.read_text())}
    for name in ("Company-eta_default_activity_code", "Sales Taxes and Charges-eta_tax_type",
                 "Sales Taxes and Charges-eta_tax_sub_type"):
        assert not fields[name]["reqd"]
        assert not fields[name]["mandatory_depends_on"]
