import json

import frappe
from frappe import _
from erpnext_egypt_compliance.erpnext_eta.einvoice_schema import get_invoice_asjson
from erpnext_egypt_compliance.erpnext_eta.invoice_permissions import get_permitted_invoice

from erpnext_egypt_compliance.erpnext_eta.legacy_einvoice import (
    get_eta_inv_datetime_diff )

from erpnext_egypt_compliance.erpnext_eta.utils import (
    download_eta_invoice_json, require_signed_invoice, update_eta_docstatus
)
from erpnext_egypt_compliance.erpnext_eta.doctype.eta_log.einvoice_logging_utils import submit_einvoice_feedback_logger, submit_einvoice_background_logger
from erpnext_egypt_compliance.erpnext_eta.utils import get_company_eta_connector
from erpnext_egypt_compliance.erpnext_eta.einvoice_submitter import EInvoiceSubmitter
from frappe.utils import add_days, add_to_date, getdate, now_datetime, nowdate

@frappe.whitelist()
def download_eta_inv_json(docname):
    get_permitted_invoice(docname)
    try:
        file_content = get_invoice_asjson(docname)

        return download_eta_invoice_json(docname, file_content)
    except Exception as e:
        frappe.throw(_("{0}").format(str(e)), title=_("ETA Validation"))

@frappe.whitelist()
def get_eta_pdf(docname):
    invoice = get_permitted_invoice(docname)
    try:
        connector = get_company_eta_connector(invoice.company)

        einvoice_submitter = EInvoiceSubmitter(connector)
        return einvoice_submitter.download_eta_pdf(docname)

    except Exception as e:
        frappe.log_error(f"ETA PDF Download Error for invoice {docname}: {str(e)}")
        frappe.throw(f"Error downloading PDF: {str(e)}")

@frappe.whitelist()
def fetch_eta_status(docname):
    invoice = get_permitted_invoice(docname, permission="write")
    connector = get_company_eta_connector(invoice.company)
    return update_eta_docstatus(connector, docname)
    

def get_batch_window_start(connector, today):
    # Bound local retries to three posting dates, not an ETA deadline.
    window_start = add_days(today, -2)
    if connector.signature_start_date:
        window_start = max(window_start, getdate(connector.signature_start_date))
    return window_start


def get_batch_invoices(company):
    try:
        
        einvoices=[]
        connector = get_company_eta_connector(company, throw_if_no_connector=False)

        if not connector or connector.submission_mode == "Manual":
            return

        today = getdate(nowdate())
        window_start = get_batch_window_start(connector, today)
        if window_start > today:
            return

        batch_size=connector.eta_batch_size or 10
        live_retry_filters = None
        if connector.submission_mode == "Live":
            live_retry_filters = [
                ["eta_signed_at", "<=", add_to_date(now_datetime(), hours=-1)],
                ["eta_signed_at", "is", "not set"],
            ]
        docs = frappe.get_all(
            "Sales Invoice",
            filters=[
                ["company", "=", company],
                ["eta_signature", "!=", ""],
                ["docstatus", "=", 1],
                ["eta_status", "=", ""],
                ["eta_submission_id", "=", ""],
                ["posting_date", "between", [window_start, today]],
            ],
            or_filters=live_retry_filters,
            pluck="name",
            limit=batch_size,
            order_by="posting_date asc, posting_time asc, creation asc",
        )

        for docname in docs:
            submit_inv = True
            time_diff = get_eta_inv_datetime_diff(docname)
            
            if connector.delay_in_hours > 0:
                if time_diff < connector.delay_in_hours:
                    submit_inv = False

            # if connector.enable_eta_grace_period_validation and time_diff > connector.einvoice_submission_grace_period:
            #     submit_inv = False

            if submit_inv:
                try:
                    inv = get_invoice_asjson(docname, as_dict=True)
                except Exception:
                    frappe.log_error(
                        title=f"ETA batch JSON build failed: {docname}",
                        message=frappe.get_traceback(),
                    )
                    continue
                einvoices.append(inv)

        if einvoices:
            submit_einvoice_background_logger(einvoices, connector, submitted_by="Agent")

    except Exception as e:
        frappe.log_error(title="Auto Submission Error", message=f"{company}: {e}")
        

def autosubmit_eta_batch_process():
    
    companies = frappe.get_all("Company", pluck="name")
    for company in companies:
        try:
            get_batch_invoices(company)
        except Exception as e:
            frappe.log_error("Auto Submission Error").format(str(e))


def log_invoices_outside_batch_window():
    today = getdate(nowdate())
    overdue_invoices = []
    for company in frappe.get_all("Company", pluck="name", order_by="name asc"):
        connector = get_company_eta_connector(company, throw_if_no_connector=False)
        if not connector or connector.submission_mode == "Manual":
            continue

        window_start = get_batch_window_start(connector, today)
        invoices = frappe.get_all(
            "Sales Invoice",
            filters=[
                ["company", "=", company],
                ["eta_signature", "!=", ""],
                ["docstatus", "=", 1],
                ["eta_submission_id", "=", ""],
                ["posting_date", "<", window_start],
            ],
            pluck="name",
            order_by="posting_date asc, name asc",
        )
        overdue_invoices.extend(f"{company}: {invoice}" for invoice in invoices)

    if overdue_invoices:
        frappe.log_error(
            title="Signed ETA invoices outside the batch window",
            message="\n".join(overdue_invoices),
        )


def autosubmit_eta_live_submission(docname, connector):
    require_signed_invoice(frappe.get_doc("Sales Invoice", docname))
    inv = get_invoice_asjson(docname, as_dict=True)
    submit_einvoice_background_logger(inv, connector, submitted_by="Agent")


@frappe.whitelist()
def submit_eta_invoice(docname, submission_reason=None):
    invoice = get_permitted_invoice(docname, permission="write")
    require_signed_invoice(invoice)
    try:
        submitted_by = frappe.session.user
        connector = get_company_eta_connector(invoice.company)
        inv = get_invoice_asjson(docname, as_dict=True)
        submit_einvoice_feedback_logger(inv, connector, submitted_by, submission_reason)

    except Exception as e:
        frappe.throw(_("Error submitting ETA invoice: {0}").format(str(e)), title=_("ETA Validation"))


@frappe.whitelist()
def check_existing_eta_logs(docname):
    """Check if there are existing ETA logs for this invoice"""
    get_permitted_invoice(docname)
    try:
        existing_logs = frappe.get_all(
            "ETA Log Documents",
            filters={
                "reference_doctype": "Sales Invoice",
                "reference_document": docname
            },
            
            fields=["parent"],
            limit=1
        )
        
        return {"has_existing_logs": len(existing_logs) > 0}
        
    except Exception as e:
        frappe.log_error(f"Error checking existing ETA logs: {str(e)}")
        return {"has_existing_logs": False}


@frappe.whitelist()
def cancel_eta_invoice(docname, reason):
    doc = get_permitted_invoice(docname, permission="cancel")
    if doc.docstatus != 1 or not doc.eta_uuid:
        frappe.throw(_("Only submitted Sales Invoices with an ETA UUID can be cancelled at ETA."))
    try:
        connector = get_company_eta_connector(doc.company)
            
        einvoice_submitter = EInvoiceSubmitter(connector)
        response = einvoice_submitter.cancel_document(doc.eta_uuid, reason)
        
        if response.get("status_code") == 200:
            doc.db_set({"eta_status": "Cancelled", "eta_cancellation_reason": reason})
            return {"status": "success"}
        
        # Handle error responses
        error_message = "An unknown error occurred"
        
        if isinstance(response, dict):
            if response.get("error"):
                error = response.get("error")
                if isinstance(error, dict) and error.get("details"):
                    details = error.get("details")
                    if isinstance(details, list) and details and isinstance(details[0], dict):
                        error_message = details[0].get("message") or error_message
                elif isinstance(error, dict) and error.get("message"):
                    error_message = error.get("message")
                elif isinstance(error, str):
                    error_message = error
            elif response.get("message"):
                error_message = response.get("message")
        
        frappe.log_error(f"ETA Cancellation Error: {str(response)}", "ETA Cancellation Error")
        return {"status": "error", "message": error_message}
        
    except Exception as e:
        frappe.log_error(f"ETA Invoice Cancellation Error: {str(e)}")
        return {"status": "error", "message": str(e)}
