import frappe
import pytest
from pydantic import BaseModel

from erpnext_egypt_compliance.erpnext_eta import einvoice_schema, pre_validation


def _patch_company(monkeypatch):
    # E-receipts are off; a Sales Invoice already has its company in memory.
    monkeypatch.setattr(frappe, "get_value", lambda *args, **kwargs: 0)


def test_no_connector_submits(monkeypatch):
    _patch_company(monkeypatch)
    monkeypatch.setattr(frappe.db, "get_value", lambda *args, **kwargs: None)
    monkeypatch.setattr(frappe, "get_list", lambda *args, **kwargs: pytest.fail("No connector permission required"))

    def fail(*args, **kwargs):
        raise AssertionError("ETA validation must not run without a connector")

    monkeypatch.setattr(pre_validation, "get_invoice_asjson", fail)

    pre_validation.validate_eta_before_submit(
        frappe._dict(name="SINV-0001", company="Test Co", posting_date="2026-10-13")
    )


def test_connector_runs_validation(monkeypatch):
    _patch_company(monkeypatch)
    monkeypatch.setattr(
        pre_validation,
        "get_company_eta_connector",
        lambda *args, **kwargs: frappe._dict(signature_start_date=None),
    )

    class _Model(BaseModel):
        x: int

    def invalid(*args, **kwargs):
        _Model(x="not-an-int")

    monkeypatch.setattr(pre_validation, "get_invoice_asjson", invalid)
    monkeypatch.setattr(pre_validation, "parse_pydantic_errors", lambda e: ["x"])

    def throw(msg, *args, **kwargs):
        raise frappe.ValidationError(msg)

    monkeypatch.setattr(frappe, "throw", throw)

    with pytest.raises(frappe.ValidationError):
        pre_validation.validate_eta_before_submit(
            frappe._dict(name="SINV-0002", company="Test Co", posting_date="2026-10-13")
        )


@pytest.mark.parametrize(("fieldname", "schema_field"), [("eta_tax_type", "taxType"), ("eta_tax_sub_type", "subType")])
def test_eta_configured_submit_rejects_blank_tax_classification(monkeypatch, fieldname, schema_field):
    _patch_company(monkeypatch)
    monkeypatch.setattr(pre_validation, "get_company_eta_connector", lambda *args, **kwargs: frappe._dict(signature_start_date=None))
    tax = {"eta_tax_type": "T1", "eta_tax_sub_type": "V009", fieldname: "  "}
    monkeypatch.setattr(einvoice_schema, "INVOICE_RAW_DATA", {"taxes": [tax]})
    monkeypatch.setattr(einvoice_schema, "get_item_tax_rate", lambda *args: 14)
    monkeypatch.setattr(pre_validation, "get_invoice_asjson", lambda *args, **kwargs: einvoice_schema._get_item_taxable_items({}, 100))

    with pytest.raises(frappe.ValidationError, match=f"Field '{schema_field}' is required"):
        pre_validation.validate_eta_before_submit(frappe._dict(name="INV", company="ETA Co"))
