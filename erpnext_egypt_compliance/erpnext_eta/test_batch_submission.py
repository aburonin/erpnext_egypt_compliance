from datetime import date, datetime, timedelta
from unittest.mock import Mock, patch

import frappe
from frappe.tests import IntegrationTestCase

from erpnext_egypt_compliance.erpnext_eta import main


class TestBatchSubmission(IntegrationTestCase):
    def test_migrate_syncs_eta_signed_at_fixture(self):
        field = frappe.get_meta("Sales Invoice").get_field("eta_signed_at")
        self.assertIsNotNone(field)
        self.assertEqual(field.fieldtype, "Datetime")
        self.assertTrue(field.read_only)
        self.assertTrue(field.no_copy)
        self.assertIn("eta_signed_at", frappe.db.get_table_columns("Sales Invoice"))

    def test_get_batch_invoices_applies_live_signature_cutoff_before_batch_limit(self):
        now = datetime(2026, 12, 12, 0, 30)
        company = f"ETA Batch Test {frappe.generate_hash(length=8)}"
        names = {}
        for label, posting_day, signature_age, submission_id in (
            ("sent", 10, 120, "eta-submission"),
            ("recent", 10, 59, ""),
            ("one-hour-old", 11, 60, ""),
            ("legacy", 12, None, ""),
        ):
            invoice = frappe.get_doc({
                "doctype": "Sales Invoice",
                "name": f"{company}-{label}",
                "company": company,
                "docstatus": 1,
                "posting_date": date(2026, 12, posting_day),
                "posting_time": "00:00:00",
                "eta_signature": "dGVzdA==",
                "eta_signed_at": now - timedelta(minutes=signature_age) if signature_age is not None else None,
                "eta_submission_id": submission_id,
                "eta_status": "",
            })
            # Only the selection query is under test, not Sales Invoice submission hooks.
            invoice.db_insert()
            names[label] = invoice.name

        for mode, expected in (
            ("Live", ["one-hour-old", "legacy"]),
            ("Batch", ["recent", "one-hour-old"]),
            ("Manual", []),
        ):
            with self.subTest(mode=mode):
                connector = frappe._dict(submission_mode=mode, eta_batch_size=2, delay_in_hours=0)
                build = Mock(side_effect=lambda name, **kwargs: {"internalID": name})
                with (
                    patch.object(main, "get_company_eta_connector", return_value=connector),
                    patch.object(main, "nowdate", return_value=now.date().isoformat()),
                    patch.object(main, "now_datetime", return_value=now),
                    patch.object(main, "get_eta_inv_datetime_diff", return_value=48),
                    patch.object(main, "get_invoice_asjson", build),
                    patch.object(main, "submit_einvoice_background_logger") as send,
                ):
                    main.get_batch_invoices(company)

                if expected:
                    send.assert_called_once_with(
                        [{"internalID": names[label]} for label in expected], connector, submitted_by="Agent",
                    )
                else:
                    build.assert_not_called()
                    send.assert_not_called()
