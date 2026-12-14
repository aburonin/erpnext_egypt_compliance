import frappe
import pytest

from erpnext_egypt_compliance.erpnext_eta.invoice_copy import (
    clear_copied_eta_submission,
)
from erpnext_egypt_compliance.hooks import doc_events

OLD_SUBMISSION = {
    "eta_status": "Cancelled",
    "eta_cancellation_reason": "Original invoice replaced",
    "eta_submission_id": "old-submission",
    "eta_uuid": "old-uuid",
    "eta_hash_key": "old-hash",
    "eta_long_key": "old-long-id",
    "eta_signature": "old-signature",
    "eta_signed_at": "2026-12-12 00:30:00",
}


@pytest.mark.parametrize("copy_fields", [{"amended_from": "OLD"}, {"is_return": 1, "return_against": "OLD"}])
def test_amended_invoice_and_credit_note_drop_copied_eta_submission(copy_fields):
    invoice = frappe.get_doc({
        "doctype": "Sales Invoice", **copy_fields, **OLD_SUBMISSION,
        "eta_exchange_rate": 50,
        "custom_eta_more_details": [{"purchase_order_number": "old-ref"}],
    })
    hook = doc_events["Sales Invoice"]["before_insert"]
    assert frappe.get_attr(hook) is clear_copied_eta_submission
    frappe.get_attr(hook)(invoice, "before_insert")

    assert all(not invoice.get(fieldname) for fieldname in OLD_SUBMISSION)
    assert invoice.custom_eta_more_details[0].purchase_order_number == "old-ref"
    assert float(invoice.eta_exchange_rate) == 50
    assert not invoice.meta.get_field("custom_eta_more_details").no_copy
    assert all(invoice.get(fieldname) == value for fieldname, value in copy_fields.items())


def test_normal_invoice_keeps_its_eta_details():
    invoice = frappe.get_doc({
        "doctype": "Sales Invoice",
        "custom_eta_more_details": [{"purchase_order_number": "new-ref"}],
    })
    clear_copied_eta_submission(invoice)
    assert invoice.custom_eta_more_details[0].purchase_order_number == "new-ref"
