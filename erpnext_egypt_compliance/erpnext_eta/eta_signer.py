# Copyright (c) 2022, Axentor LLC
# For license information, please see license.txt

import base64

import frappe
from frappe.utils import now_datetime

from erpnext_egypt_compliance.erpnext_eta.einvoice_schema import get_invoice_asjson
from erpnext_egypt_compliance.erpnext_eta.invoice_permissions import (
    get_permitted_invoice,
    get_visible_sales_invoices,
)
from erpnext_egypt_compliance.erpnext_eta.utils import (
    get_company_eta_connector,
    require_submitted_invoice,
)

@frappe.whitelist()
def get_invoice_names_to_sign(company):
    connector = get_company_eta_connector(company, throw_if_no_connector=False)
    if not connector:
        return []
    # Accounting Approval keeps the invoice in draft until the final approval.
    filters = [["docstatus", "=", 1], ["company", "=", company], ["eta_signature", "=", ""]]
    if connector.signature_start_date:
        filters.append(["posting_date", ">=", connector.signature_start_date])
    return [{"name": invoice.name} for invoice in get_visible_sales_invoices(filters, order_by="posting_date")]


@frappe.whitelist()
def get_eta_invoice_for_signer(docname):
    require_submitted_invoice(get_permitted_invoice(docname))
    try:
        inv = get_invoice_asjson(docname, as_dict=True)
        inv.pop("signatures")
        inv["documentTypeVersion"] = "1.0"
        return inv
    except Exception as e:
        trace = frappe.get_traceback()
        frappe.log_error(
            title=f"Failed to get ETA Invoice for signer {docname}",
            message=trace,
        )
        return {"error": f"Failed to get ETA Invoice {str(e)}"}


@frappe.whitelist()
def set_invoice_signature(docname, signature, doctype="Sales Invoice"):
    if doctype != "Sales Invoice":
        frappe.throw(frappe._("Only Sales Invoices can be signed here."))
    invoice = get_permitted_invoice(docname, permission="write")
    require_submitted_invoice(invoice)
    if invoice.eta_uuid or invoice.eta_status:
        frappe.throw(frappe._("This Sales Invoice already has a submission status or ETA UUID; it cannot be re-signed."))
    try:
        if not signature or not base64.b64decode(signature, validate=True):
            raise ValueError
    except (ValueError, TypeError):
        frappe.throw(frappe._("Expected a non-empty Base64 ETA signature."))
    connector = get_company_eta_connector(invoice.company)
    invoice.db_set({"eta_signature": signature, "eta_signed_at": now_datetime()})
    if connector and connector.submission_mode=='Live':
        enqueue_invoice_live_submission(docname ,connector)
    
    return "Signature Received"


def enqueue_invoice_live_submission(docname , connector):
    """Enqueue invoice for background submission after signature is set"""
    try:
        
            # Use Frappe's background job system
        frappe.enqueue(
            method="erpnext_egypt_compliance.erpnext_eta.main.autosubmit_eta_live_submission",
            queue="short",
            docname=docname,
            connector=connector,
            job_name=f"eta_submission_{docname}",
            enqueue_after_commit=True,
        )
        frappe.log_error(f"Invoice {docname} queued for ETA submission")
            
    except Exception as e:
        frappe.log_error(f"Failed to enqueue invoice {docname} for submission: {str(e)}")
