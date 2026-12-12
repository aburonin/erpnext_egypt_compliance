from collections import Counter
from unittest.mock import Mock, call

import frappe
import pytest

from erpnext_egypt_compliance.erpnext_eta import ereceipt_schema, eta_signer, main
from erpnext_egypt_compliance.erpnext_eta.doctype.eta_log.eta_log import ETALog
from erpnext_egypt_compliance.erpnext_eta.doctype.eta_pos_connector.eta_pos_connector import (
    ETAPOSConnector,
)
from erpnext_egypt_compliance.erpnext_eta.report.eta_sales_invoices_status import (
    eta_sales_invoices_status,
)


@pytest.mark.parametrize(("endpoint", "args", "permission"), (
    (main.download_eta_inv_json, ("INV",), "read"),
    (main.get_eta_pdf, ("INV",), "read"),
    (main.fetch_eta_status, ("INV",), "write"),
    (main.submit_eta_invoice, ("INV",), "write"),
    (main.cancel_eta_invoice, ("INV", "reason"), "cancel"),
    (main.check_existing_eta_logs, ("INV",), "read"),
    (eta_signer.get_eta_invoice_for_signer, ("INV",), "read"),
    (eta_signer.set_invoice_signature, ("INV", "dGVzdA=="), "write"),
    (ereceipt_schema.build_erceipt_json, ("INV", "POS Invoice"), "read"),
    (ereceipt_schema.download_ereceipt_json, ("INV", "Sales Invoice"), "read"),
    (ereceipt_schema.fetch_ereceipt_status, ("INV", False), "read"),
    (ereceipt_schema.submit_ereceipt, ("INV", "Profile", "POS Invoice", False), "write"),
), ids=lambda value: value.__name__ if callable(value) else str(value))
def test_invoice_endpoints_check_permission_before_processing(monkeypatch, endpoint, args, permission):
    def deny(requested_permission):
        if requested_permission == permission:
            raise frappe.PermissionError("invoice permission denied")

    invoice = Mock()
    invoice.check_permission.side_effect = deny
    monkeypatch.setattr(frappe, "get_doc", Mock(return_value=invoice))

    with pytest.raises(frappe.PermissionError, match="invoice permission denied"):
        endpoint(*args)

    expected = [call.check_permission("read")]
    if permission != "read":
        expected.append(call.check_permission(permission))
    assert invoice.mock_calls == expected


@pytest.mark.parametrize("endpoint", (ETALog.get_submission_status, ETALog.update_receipts_status,
                                       ETALog.update_documents_status, ETAPOSConnector.refresh_eta_token))
def test_admin_endpoints_check_role_before_reload(monkeypatch, endpoint):
    def deny(roles):
        assert roles == ("ETA Manager", "System Manager")
        raise frappe.PermissionError("ETA administrator required")

    monkeypatch.setattr(frappe, "only_for", deny)
    doc = Mock()
    doc._check_refresh_permission = lambda *args, **kwargs: ETALog._check_refresh_permission(doc, *args, **kwargs)
    with pytest.raises(frappe.PermissionError, match="ETA administrator required"):
        endpoint(doc)
    doc.reload.assert_not_called()


def test_eta_log_cannot_refresh_documents_hidden_from_administrator_role(monkeypatch):
    monkeypatch.setattr(frappe, "only_for", Mock())
    denied_invoice = Mock()
    denied_invoice.check_permission.side_effect = frappe.PermissionError("treasury denied")
    monkeypatch.setattr(frappe, "get_doc", Mock(return_value=denied_invoice))
    log = Mock()
    log.documents = [frappe._dict(reference_document="INV", reference_doctype="Sales Invoice")]
    with pytest.raises(frappe.PermissionError, match="treasury denied"):
        ETALog._check_refresh_permission(log, "write")
    denied_invoice.check_permission.assert_called_once_with("read")


def test_signer_names_and_status_report_filter_query_and_document_permissions(monkeypatch):
    invoices = {}
    for name, visible, total in (("VISIBLE", True, 114), ("DENIED-BY-DOCUMENT", False, 500)):
        invoices[name] = frappe._dict(name=name, has_permission=Mock(return_value=visible),
                                     eta_status="", eta_signature="", posting_date="2026-01-02", grand_total=total)

    get_list = Mock(return_value=list(invoices))  # query hook already removed a third hidden invoice
    monkeypatch.setattr(frappe, "get_list", get_list)
    get_doc = Mock(side_effect=lambda doctype, name: invoices[name])
    monkeypatch.setattr(frappe, "get_doc", get_doc)
    connector = Mock(return_value=frappe._dict(signature_start_date="2026-01-01"))
    monkeypatch.setattr(eta_signer, "get_company_eta_connector", connector)
    monkeypatch.setattr(eta_sales_invoices_status, "get_company_eta_connector", connector)

    assert eta_signer.get_invoice_names_to_sign("ETA Co") == [{"name": "VISIBLE"}]
    _, rows = eta_sales_invoices_status.execute({"company": "ETA Co", "from_date": "2026-01-01", "to_date": "2026-01-02"})

    assert [(row["invs_count"], row["total"]) for row in rows] == [(1, 114)] * 3
    assert Counter(call.args for call in get_doc.call_args_list) == {
        ("Sales Invoice", "VISIBLE"): 2, ("Sales Invoice", "DENIED-BY-DOCUMENT"): 2,
    }
    assert all(call.args == ("Sales Invoice",) for call in get_list.call_args_list)
    assert all(invoice.has_permission.call_count == 2 for invoice in invoices.values())


@pytest.mark.parametrize(("docstatus", "uuid"), [(0, "uuid"), (2, "uuid"), (1, "")])
def test_cancel_eta_invoice_requires_submitted_invoice_and_uuid(monkeypatch, docstatus, uuid):
    invoice = Mock(docstatus=docstatus, eta_uuid=uuid)
    monkeypatch.setattr(frappe, "get_doc", Mock(return_value=invoice))
    connector = Mock()
    monkeypatch.setattr(main, "get_company_eta_connector", connector)

    with pytest.raises(frappe.ValidationError, match="submitted Sales Invoices with an ETA UUID"):
        main.cancel_eta_invoice("INV", "reason")

    assert invoice.check_permission.call_args_list == [call("read"), call("cancel")]
    connector.assert_not_called()
    invoice.db_set.assert_not_called()
