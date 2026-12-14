# Copyright (c) 2022, Axentor, LLC and contributors
# For license information, please see license.txt

from collections import defaultdict

from frappe.utils import getdate

from erpnext_egypt_compliance.erpnext_eta.invoice_permissions import get_visible_sales_invoices
from erpnext_egypt_compliance.erpnext_eta.utils import get_company_eta_connector


STATUSES = ("Submitted", "Valid", "Invalid", "Rejected", "Cancelled", "Signed Not Submitted", "Not Signed")


def execute(filters=None):
    columns = get_columns()
    if not filters or not all(filters.get(key) for key in ("company", "from_date", "to_date")):
        return columns, []

    invoices = list(get_visible_sales_invoices(
        {
            "docstatus": 1,
            "company": filters["company"],
            "posting_date": ["between", [filters["from_date"], filters["to_date"]]],
        },
        order_by="posting_date",
    ))
    connector = get_company_eta_connector(filters["company"], throw_if_no_connector=False)
    start_date = connector.signature_start_date if connector else None
    by_status = defaultdict(lambda: defaultdict(list))
    for invoice in invoices:
        status = (invoice.eta_status or "").title()
        if not status:
            if invoice.eta_signature:
                status = "Signed Not Submitted"
            elif connector and (not start_date or getdate(invoice.posting_date) >= getdate(start_date)):
                status = "Not Signed"
        by_status[status][invoice.posting_date].append(invoice)

    data = []
    for status in STATUSES:
        by_date = by_status.get(status)
        if not by_date:
            continue
        data.append(_total_row(status, [invoice for day in by_date.values() for invoice in day], indent=1))
        for date, day in by_date.items():
            data.append(_total_row(status, day, parent=status, child=date, indent=2))
    data.append(_total_row("<b> Total Submitted Invoices </b>", invoices))
    return columns, data


def _total_row(status, invoices, **fields):
    return dict(inv_status=status, invs_count=len(invoices), total=sum(invoice.grand_total for invoice in invoices), **fields)


def get_columns():
    return [
        {"fieldname": "inv_status", "label": "Status", "fieldtype": "Data", "width": 200},
        {"fieldname": "child", "label": "Date", "fieldtype": "Data", "width": 150},
        {"fieldname": "invs_count", "label": "Count", "fieldtype": "Int", "width": 150},
        {"fieldname": "total", "label": "Grand Total", "fieldtype": "Currency", "width": 150},
    ]
