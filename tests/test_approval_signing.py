from datetime import datetime
from unittest.mock import Mock

import frappe
import pytest

from erpnext_egypt_compliance.erpnext_eta import eta_signer, main


@pytest.fixture
def invoice(monkeypatch):
    invoice = frappe._dict(name="SINV-TEST", company="ETA Co", docstatus=0, eta_signature="", check_permission=Mock(), db_set=Mock())
    monkeypatch.setattr(frappe, "get_doc", Mock(return_value=invoice))
    def throw(message):
        raise frappe.ValidationError(message)

    monkeypatch.setattr(frappe, "throw", throw)
    return invoice


def test_signer_list_never_includes_draft_even_with_old_connector_flag(monkeypatch):
    monkeypatch.setattr(eta_signer, "get_company_eta_connector", Mock(return_value=frappe._dict(
        signature_start_date="2026-01-01", all_docstatus=1,
    )))
    get_list = Mock(return_value=[])
    monkeypatch.setattr(frappe, "get_list", get_list)

    assert eta_signer.get_invoice_names_to_sign("ETA Co") == []
    assert ["docstatus", "=", 1] in get_list.call_args.kwargs["filters"]


def test_draft_is_neither_fetched_for_signing_nor_signed_or_sent(monkeypatch, invoice):
    enqueue = Mock()
    monkeypatch.setattr(frappe, "enqueue", enqueue)
    for entrypoint, args in (
        (eta_signer.get_eta_invoice_for_signer, (invoice.name,)),
        (eta_signer.set_invoice_signature, (invoice.name, "dGVzdA==")),
        (main.submit_eta_invoice, (invoice.name,)),
        (main.autosubmit_eta_live_submission, (invoice.name, None)),
    ):
        with pytest.raises(frappe.ValidationError, match="Only submitted Sales Invoices"):
            entrypoint(*args)
    invoice.db_set.assert_not_called()
    enqueue.assert_not_called()


def test_submitted_unsigned_invoice_cannot_be_sent(invoice):
    invoice.docstatus = 1
    with pytest.raises(frappe.ValidationError, match="Sign the Sales Invoice"):
        main.submit_eta_invoice(invoice.name)


@pytest.mark.parametrize(("uuid", "status"), [("eta-id", ""), ("", "Valid"), ("eta-id", "Submitted")])
def test_set_invoice_signature_does_not_enqueue_another_accepted_invoice(monkeypatch, invoice, uuid, status):
    invoice.update(docstatus=1, eta_uuid=uuid, eta_status=status)
    monkeypatch.setattr(eta_signer, "get_company_eta_connector", Mock(return_value=frappe._dict(submission_mode="Live")))
    enqueue = Mock()
    monkeypatch.setattr(eta_signer, "enqueue_invoice_live_submission", enqueue)

    with pytest.raises(frappe.ValidationError, match="cannot be re-signed"):
        eta_signer.set_invoice_signature(invoice.name, "dGVzdA==")

    invoice.db_set.assert_not_called()
    enqueue.assert_not_called()


def test_set_invoice_signature_records_signing_time_before_live_enqueue(monkeypatch, invoice):
    now = datetime(2026, 12, 12, 0, 30)
    invoice.docstatus = 1
    connector = frappe._dict(submission_mode="Live")
    monkeypatch.setattr(eta_signer, "get_company_eta_connector", Mock(return_value=connector))
    monkeypatch.setattr(eta_signer, "now_datetime", lambda: now)

    def assert_signature_recorded(*args):
        invoice.db_set.assert_called_once_with({"eta_signature": "dGVzdA==", "eta_signed_at": now})

    enqueue = Mock(side_effect=assert_signature_recorded)
    monkeypatch.setattr(eta_signer, "enqueue_invoice_live_submission", enqueue)

    assert eta_signer.set_invoice_signature(invoice.name, "dGVzdA==") == "Signature Received"
    enqueue.assert_called_once_with(invoice.name, connector)
