from datetime import date
from unittest.mock import Mock

import frappe
import pytest

from erpnext_egypt_compliance.erpnext_eta import main


@pytest.mark.parametrize(("signature_start_date", "expected_start"), [
    (None, date(2026, 12, 10)),
    ("2026-12-11", date(2026, 12, 11)),
])
def test_batch_sends_yesterday_invoice_within_bounded_window(monkeypatch, signature_start_date, expected_start):
    connector = frappe._dict(submission_mode="Batch", eta_batch_size=10,
                            signature_start_date=signature_start_date, delay_in_hours=0)
    monkeypatch.setattr(main, "get_company_eta_connector", Mock(return_value=connector))
    monkeypatch.setattr(main, "nowdate", lambda: "2026-12-12")

    def list_invoices(_doctype, *, filters, **kwargs):
        assert ["posting_date", "between", [expected_start, date(2026, 12, 12)]] in filters
        return ["YESTERDAY"]

    monkeypatch.setattr(frappe, "get_all", list_invoices)
    monkeypatch.setattr(main, "get_eta_inv_datetime_diff", Mock(return_value=24))
    monkeypatch.setattr(main, "get_invoice_asjson", Mock(return_value={"internalID": "YESTERDAY"}))
    send = Mock()
    monkeypatch.setattr(main, "submit_einvoice_background_logger", send)

    main.get_batch_invoices("ETA Co")

    send.assert_called_once_with([{"internalID": "YESTERDAY"}], connector, submitted_by="Agent")
