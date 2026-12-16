import frappe


def get_permitted_invoice(docname, *, doctype="Sales Invoice", permission="read"):
    if doctype not in ("Sales Invoice", "POS Invoice"):
        frappe.throw(frappe._("Expected a Sales Invoice or POS Invoice."), frappe.PermissionError)
    invoice = frappe.get_doc(doctype, docname)
    # Egypt Accounting applies its treasury visibility hook on read, not on write.
    invoice.check_permission("read")
    if permission != "read":
        invoice.check_permission(permission)
    return invoice


def get_visible_sales_invoices(filters, order_by):
    # get_list applies query conditions; check document hooks as well before returning any rows.
    for name in frappe.get_list("Sales Invoice", filters=filters, order_by=order_by, pluck="name", limit=0):
        invoice = frappe.get_doc("Sales Invoice", name)
        if invoice.has_permission("read"):
            yield invoice
