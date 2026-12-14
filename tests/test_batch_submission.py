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


def test_get_batch_invoices_logs_json_failure_and_sends_next_invoice(monkeypatch):
    connector = frappe._dict(submission_mode="Batch", eta_batch_size=10, delay_in_hours=0)
    monkeypatch.setattr(main, "get_company_eta_connector", Mock(return_value=connector))
    monkeypatch.setattr(frappe, "get_all", Mock(return_value=["BROKEN", "GOOD"]))
    monkeypatch.setattr(main, "get_eta_inv_datetime_diff", Mock(return_value=24))
    good_invoice = {"internalID": "GOOD"}
    monkeypatch.setattr(main, "get_invoice_asjson", Mock(side_effect=[ValueError("bad JSON"), good_invoice]))
    send = Mock()
    monkeypatch.setattr(main, "submit_einvoice_background_logger", send)
    log_error = Mock()
    monkeypatch.setattr(frappe, "log_error", log_error)

    main.get_batch_invoices("ETA Co")

    send.assert_called_once_with([good_invoice], connector, submitted_by="Agent")
    log_error.assert_called_once()
    assert "BROKEN" in log_error.call_args.kwargs["title"]
    assert "bad JSON" in log_error.call_args.kwargs["message"]


@pytest.mark.parametrize("has_overdue", [False, True])
def test_log_invoices_outside_batch_window_uses_company_cutoffs_and_one_error_log(monkeypatch, has_overdue):
    from erpnext_egypt_compliance.hooks import scheduler_events

    assert f"{main.__name__}.log_invoices_outside_batch_window" in scheduler_events["daily_long"]
    monkeypatch.setattr(main, "nowdate", lambda: "2026-12-12")
    connectors = {
        "Batch Co": frappe._dict(submission_mode="Batch"),
        "Live Co": frappe._dict(submission_mode="Live", signature_start_date="2026-12-11"),
        "Manual Co": frappe._dict(submission_mode="Manual"),
        "Unconfigured Co": None,
    }
    monkeypatch.setattr(main, "get_company_eta_connector", lambda company, **kwargs: connectors[company])
    get_all = Mock(side_effect=[list(connectors), ["OLD-1"] if has_overdue else [], ["OLD-2"] if has_overdue else []])
    monkeypatch.setattr(frappe, "get_all", get_all)
    log_error = Mock()
    monkeypatch.setattr(frappe, "log_error", log_error)

    main.log_invoices_outside_batch_window()

    assert [call.args for call in get_all.call_args_list] == [("Company",), ("Sales Invoice",), ("Sales Invoice",)]
    for call, company, cutoff_day in zip(get_all.call_args_list[1:], list(connectors)[:2], [10, 11], strict=True):
        assert call.kwargs["filters"] == [
            ["company", "=", company],
            ["eta_signature", "!=", ""],
            ["docstatus", "=", 1],
            ["eta_submission_id", "=", ""],
            ["posting_date", "<", date(2026, 12, cutoff_day)],
        ]
    if has_overdue:
        log_error.assert_called_once_with(
            title="Signed ETA invoices outside the batch window", message="Batch Co: OLD-1\nLive Co: OLD-2",
        )
    else:
        log_error.assert_not_called()
