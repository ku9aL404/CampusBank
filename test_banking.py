"""Automated unit, integration, and GUI navigation tests for CampusBank.

Uses a temporary SQLite database so live campusbank.db records are never touched.
"""
import csv
from datetime import datetime
import os
from pathlib import Path
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

import banking
import database
import gui
from ui_admin import ADMIN_NAV
from ui_student import STUDENT_NAV
from ui_theme import DataTable


class CampusBankTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        database.DB_PATH = Path(cls.temp_dir.name) / "campusbank_test.db"

    @classmethod
    def tearDownClass(cls):
        cls.temp_dir.cleanup()

    def setUp(self):
        if database.DB_PATH.exists():
            database.DB_PATH.unlink()
        database.initialize_database()


class TestSecurityAndValidation(CampusBankTestCase):
    def test_hash_and_verify_secret(self):
        salt, digest = banking.hash_secret("4321")
        self.assertTrue(banking.verify_secret("4321", salt, digest))
        self.assertFalse(banking.verify_secret("1234", salt, digest))

    def test_validate_pin_and_admin_password(self):
        banking.validate_pin("1234")
        banking.validate_pin("12345678")
        for bad_pin in ("123", "123456789", "abcd", "12a4"):
            with self.assertRaises(ValueError):
                banking.validate_pin(bad_pin)
        banking.validate_admin_password("StrongPass123")
        with self.assertRaises(ValueError):
            banking.validate_admin_password("short")

    def test_parse_whole_amount(self):
        self.assertEqual(banking.parse_whole_amount("250"), 250)
        self.assertEqual(banking.parse_whole_amount("0", allow_zero=True), 0)
        for bad in ["", "   ", "-10", "12.5", "abc", "0"]:
            with self.assertRaises(ValueError):
                banking.parse_whole_amount(bad)


class TestStudentAuthAndProfile(CampusBankTestCase):
    def test_registration_and_login_success(self):
        acct = banking.register_student(
            "s26cse01", "Aarav Sharma", "B.Tech CSE", 1,
            "Aarav@Example.COM", "9876543210", "4567", 1500,
        )
        self.assertTrue(acct.startswith("CB"))
        student = banking.authenticate_student(acct.lower(), "4567")
        self.assertEqual(student["student_id"], "S26CSE01")
        self.assertEqual(student["email"], "aarav@example.com")
        self.assertEqual(student["balance"], 1500)

    def test_registration_rejects_invalid_fields_and_duplicates(self):
        banking.register_student(
            "S26CSE01", "Aarav", "B.Tech CSE", 1, "a@example.com", "9876543210", "1234", 0
        )
        # Duplicate student ID or email
        with self.assertRaises(ValueError):
            banking.register_student(
                "S26CSE01", "Dup", "B.Tech CSE", 1, "other@example.com", "9876543211", "1234", 0
            )
        with self.assertRaises(ValueError):
            banking.register_student(
                "S26CSE02", "Dup Email", "B.Tech CSE", 1, "a@example.com", "9876543212", "1234", 0
            )
        for bad_mail in ["invalid-email", "@example.com", "a@.com", "a@b.", "a b@example.com"]:
            with self.assertRaises(ValueError):
                banking.register_student(
                    "S26CSE03", "Bad Mail", "B.Tech CSE", 1, bad_mail, "9876543213", "1234", 0
                )
        with self.assertRaises(ValueError):
            banking.register_student(
                "S26CSE04", "Bad Year", "B.Tech CSE", 9, "ok@example.com", "9876543214", "1234", 0
            )

    def test_login_wrong_pin_and_blocked_account(self):
        acct = banking.register_student(
            "S26CSE05", "Neha Verma", "BBA", 2, "neha@example.com", "9876543215", "2468", 500
        )
        with self.assertRaises(ValueError):
            banking.authenticate_student(acct, "0000")
        banking.set_account_status(acct, "BLOCKED")
        with self.assertRaises(ValueError):
            banking.authenticate_student(acct, "2468")

    def test_change_pin(self):
        acct = banking.register_student(
            "S26CSE06", "Riya", "BCA", 1, "riya@example.com", "9876543216", "1111", 100
        )
        with self.assertRaises(ValueError):
            banking.change_pin(acct, "9999", "2222")
        banking.change_pin(acct, "1111", "2222")
        self.assertEqual(banking.authenticate_student(acct, "2222")["name"], "Riya")

    def test_forgotten_pin_recovery(self):
        account = banking.register_student(
            "SREC001", "Recovery Student", "BCA", 1,
            "recover@example.com", "9876543210", "1234",
            100, "What is your favourite city?", "Mumbai",
        )
        self.assertEqual(
            banking.get_pin_recovery_question(account),
            "What is your favourite city?",
        )
        with self.assertRaises(ValueError):
            banking.reset_forgotten_pin(account, "Wrong answer", "5678")
        banking.reset_forgotten_pin(account, "mumbai", "5678")
        self.assertEqual(banking.authenticate_student(account, "5678")["account_number"], account)


class TestBankingOperationsAndIntegrity(CampusBankTestCase):
    def setUp(self):
        super().setUp()
        self.acct1 = banking.register_student(
            "TEST001", "Test One", "B.Tech CSE", 1, "t1@example.com", "9876543210", "1234", 1000
        )
        self.acct2 = banking.register_student(
            "TEST002", "Test Two", "B.Tech CSE", 1, "t2@example.com", "9876543211", "5678", 500
        )

    def test_deposit_withdraw_and_guards(self):
        self.assertEqual(banking.deposit(self.acct1.lower(), 250), 1250)
        self.assertEqual(banking.withdraw(self.acct1, 250), 1000)
        with self.assertRaises(ValueError):
            banking.deposit(self.acct1, 0)
        with self.assertRaises(ValueError):
            banking.withdraw(self.acct1, -50)
        with self.assertRaises(ValueError):
            banking.withdraw(self.acct1, 5000)
        self.assertEqual(banking.get_account(self.acct1)["balance"], 1000)

    def test_transfer_atomicity_and_blocked_account(self):
        self.assertEqual(banking.transfer(self.acct1, self.acct2, 300), (700, 800))
        with self.assertRaises(ValueError):
            banking.transfer(self.acct1, self.acct1, 10)
        with self.assertRaises(ValueError):
            banking.transfer(self.acct1, "CBNOTEXIST", 10)
        with self.assertRaises(ValueError):
            banking.transfer(self.acct1, self.acct2, 10_000)

        banking.set_account_status(self.acct2, "BLOCKED")
        with self.assertRaises(ValueError):
            banking.transfer(self.acct1, self.acct2, 50)
        with self.assertRaises(ValueError):
            banking.deposit(self.acct2, 50)
        self.assertEqual(banking.get_account(self.acct1)["balance"], 700)
        self.assertEqual(banking.get_account(self.acct2)["balance"], 800)

    def test_receipt_scoping_and_search(self):
        banking.deposit(self.acct1, 400)
        txs = banking.transaction_history(self.acct1, search="deposit")
        self.assertGreaterEqual(len(txs), 1)
        tx_id = txs[0]["transaction_id"]

        receipt = banking.get_transaction_receipt(self.acct1, tx_id)
        self.assertEqual(receipt["reference"], f"CB-TXN-{tx_id:06d}")
        self.assertEqual(receipt["account_number"], self.acct1)

        # Student 2 must not access Student 1's receipt
        with self.assertRaises(ValueError):
            banking.get_transaction_receipt(self.acct2, tx_id)

    def test_monthly_statement_and_csv_export(self):
        month = datetime.now().strftime("%Y-%m")
        banking.deposit(self.acct1, 500)
        banking.withdraw(self.acct1, 200)
        stmt = banking.student_statement(self.acct1, month)
        self.assertEqual(stmt["opening_balance"], 0)
        self.assertEqual(stmt["total_deposits"], 1500)
        self.assertEqual(stmt["total_withdrawals"], 200)
        self.assertEqual(stmt["closing_balance"], 1300)

        csv_path = Path(self.temp_dir.name) / "stmt.csv"
        banking.export_csv(
            str(csv_path),
            ["Date", "Type", "Amount"],
            stmt["transactions"],
            ["created_at", "transaction_type", "amount"],
        )
        with csv_path.open("r", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[0], ["Date", "Type", "Amount"])
        self.assertEqual(len(rows) - 1, len(stmt["transactions"]))


class TestFeesExpensesAndAdminStats(CampusBankTestCase):
    def test_fees_expenses_and_admin_statistics(self):
        acct1 = banking.register_student(
            "TEST001", "Test One", "B.Tech CSE", 1, "t1@example.com", "9876543210", "1234", 1000
        )
        acct2 = banking.register_student(
            "TEST002", "Test Two", "B.Tech CSE", 2, "t2@example.com", "9876543211", "5678", 500
        )

        fee1 = banking.create_fee("TEST001", "Library Fee", 200, "2026-11-30")
        fee2 = banking.create_fee("TEST002", "Lab Fee", 300, " 2026-12-01 ")
        with self.assertRaises(ValueError):
            banking.create_fee("TEST001", "Bad Date", 100, "30-11-2026")

        self.assertEqual(banking.pay_fee(acct1, fee1), 800)
        with self.assertRaises(ValueError):
            banking.pay_fee(acct1, fee1)

        banking.add_expense("TEST001", "Food", 150, "Lunch")
        banking.add_expense("TEST002", "Transport", 80, "Metro")
        self.assertEqual(banking.expense_summary("TEST001")["total"], 150)

        banking.set_account_status(acct2, "BLOCKED")
        banking.create_admin("testadmin", "LongTestingPass123")
        self.assertTrue(banking.authenticate_admin("testadmin", "LongTestingPass123"))
        self.assertFalse(banking.authenticate_admin("testadmin", "WrongPass999"))

        stats = banking.admin_statistics()
        self.assertEqual(stats["total_students"], 2)
        self.assertEqual(stats["total_accounts"], 2)
        self.assertEqual(stats["active_accounts"], 1)
        self.assertEqual(stats["blocked_accounts"], 1)
        self.assertEqual(stats["pending_fees"], 1)
        self.assertEqual(stats["pending_fees_amount"], 300)
        self.assertEqual(stats["total_balances"], 1300)
        self.assertGreaterEqual(stats["monthly_transactions"], 3)

        report = banking.admin_expense_report()
        self.assertEqual(report["total"], 230)
        self.assertEqual(report["count"], 2)

        pending_fees = banking.list_all_fees(status="PENDING")
        self.assertEqual(len(pending_fees), 1)
        self.assertEqual(pending_fees[0]["payment_id"], fee2)

        overview = banking.student_overview_data(acct1)
        self.assertEqual(overview["account"]["balance"], 800)
        self.assertEqual(overview["pending_fees_total"], 0)


class TestPhase2Features(CampusBankTestCase):
    def setUp(self):
        super().setUp()
        self.acct1 = banking.register_student(
            "P2001", "Priya Nair", "B.Tech IT", 2, "priya@example.com", "9876500001", "1234", 5000
        )
        self.acct2 = banking.register_student(
            "P2002", "Karan Patel", "B.Tech IT", 2, "karan@example.com", "9876500002", "5678", 1000
        )
        banking.create_admin("superadmin", "AdminSecretPass123")

    def test_monthly_budget_planner_and_warnings(self):
        month = datetime.now().strftime("%Y-%m")
        banking.set_budget("P2001", "OVERALL", 1000, month)
        banking.set_budget("P2001", "Food", 500, month)
        banking.add_expense("P2001", "Food", 450, "Mess & snacks")

        status = banking.budget_status("P2001", month)
        self.assertEqual(status["overall"]["status"], "OK")
        self.assertEqual(status["categories"][0]["status"], "WARNING")
        self.assertEqual(len(status["warnings"]), 1)

        banking.add_expense("P2001", "Food", 200, "Dinner")
        banking.add_expense("P2001", "Transport", 400, "Cab")
        status2 = banking.budget_status("P2001", month)
        self.assertEqual(status2["overall"]["status"], "EXCEEDED")
        self.assertEqual(status2["categories"][0]["status"], "EXCEEDED")
        self.assertEqual(len(status2["warnings"]), 2)

        banking.delete_budget("P2001", "Food", month)
        status3 = banking.budget_status("P2001", month)
        self.assertEqual(status3["categories"], [])

    def test_fee_reminders_and_edit_fee(self):
        overdue_id = banking.create_fee(
            "P2001", "Library Fine", 150, "2026-11-10", admin_username="superadmin"
        )
        soon_id = banking.create_fee(
            "P2001", "Lab Fee", 400, "2026-11-28", admin_username="superadmin"
        )
        upcoming_id = banking.create_fee(
            "P2001", "Hostel Fee", 2000, "2026-12-20", admin_username="superadmin"
        )
        reminders = banking.fee_reminders("P2001", today_str="2026-11-25")
        self.assertEqual([f["payment_id"] for f in reminders["overdue"]], [overdue_id])
        self.assertEqual([f["payment_id"] for f in reminders["due_soon"]], [soon_id])
        self.assertEqual([f["payment_id"] for f in reminders["upcoming"]], [upcoming_id])
        self.assertEqual(reminders["total_pending_amount"], 2550)
        self.assertEqual(len(reminders["alerts"]), 2)

        # Admin modifies pending fee and logs audit entry
        updated = banking.update_fee(
            soon_id, "Lab Maintenance Fee", 450, "2026-11-29", admin_username="superadmin"
        )
        self.assertEqual(updated["amount"], 450)

        # Paid fees cannot be edited
        banking.pay_fee(self.acct1, overdue_id)
        with self.assertRaises(ValueError):
            banking.update_fee(overdue_id, "Changed", 100, admin_username="superadmin")

    def test_pdf_statement_generation_multipage(self):
        month = datetime.now().strftime("%Y-%m")
        for i in range(25):
            banking.deposit(self.acct1, 10 + i)
        pdf_path = Path(self.temp_dir.name) / "multipage_statement.pdf"
        saved = banking.export_statement_pdf(self.acct1, month, str(pdf_path))
        data = Path(saved).read_bytes()
        self.assertTrue(data.startswith(b"%PDF-1.4"))
        self.assertIn(b"%%EOF", data[-32:])
        self.assertIn(b"Page 2 of 2", data)
        self.assertIn(b"Transactions \\(continued\\) -", data)
        self.assertNotIn(b"Transactions \\(continued\\) ?", data)

    def test_student_profile_and_preferences(self):
        updated = banking.update_student_profile("P2001", "priya.new@example.com", "9988776655")
        self.assertEqual(updated["email"], "priya.new@example.com")
        self.assertEqual(updated["phone"], "9988776655")

        # Duplicate email owned by another student must fail
        with self.assertRaises(ValueError):
            banking.update_student_profile("P2001", "karan@example.com", "9988776655")
        with self.assertRaises(ValueError):
            banking.update_student_profile("P2001", "bad-email", "123")

        prefs = banking.update_student_preferences("P2001", 75, 10, 1000)
        self.assertEqual(prefs["budget_warning_pct"], 75)
        self.assertEqual(prefs["fee_reminder_days"], 10)
        self.assertEqual(prefs["low_balance_alert"], 1000)

        with self.assertRaises(ValueError):
            banking.update_student_preferences("P2001", 20, 10, 1000)

    def test_audit_logs_and_backup_restore(self):
        banking.set_account_status(self.acct2, "BLOCKED", admin_username="superadmin")
        banking.create_fee("P2001", "Exam Fee", 600, "2026-12-05", admin_username="superadmin")

        logs = banking.list_audit_logs()
        actions = [entry["action"] for entry in logs]
        self.assertIn("ACCOUNT_STATUS_CHANGED", actions)
        self.assertIn("FEE_CREATED", actions)

        backup_file = Path(self.temp_dir.name) / "campusbank_snapshot.db"
        banking.create_admin_backup(str(backup_file), admin_username="superadmin")
        info = banking.inspect_backup_file(str(backup_file))
        self.assertEqual(info["students"], 2)

        # Mutate live DB after backup
        banking.deposit(self.acct1, 2000)
        self.assertEqual(banking.get_account(self.acct1)["balance"], 7000)

        # Corrupt / non-SQLite files must be rejected
        bad_file = Path(self.temp_dir.name) / "invalid.db"
        bad_file.write_bytes(b"not a sqlite file at all" * 20)
        with self.assertRaises(ValueError):
            banking.restore_admin_backup(str(bad_file), admin_username="superadmin")

        # Restore validated snapshot -> balance returns to 5000 and restore is audited
        restore_res = banking.restore_admin_backup(str(backup_file), admin_username="superadmin")
        self.assertTrue(Path(restore_res["safety_backup"]).exists())
        self.assertEqual(banking.get_account(self.acct1)["balance"], 5000)
        restored_actions = [e["action"] for e in banking.list_audit_logs()]
        self.assertIn("BACKUP_RESTORED", restored_actions)

    def test_db_path_resolution_for_frozen_packaging(self):
        with patch.dict(os.environ, {"CAMPUSBANK_DB_PATH": "C:\\temp\\custom.db"}, clear=False):
            self.assertEqual(database.resolve_default_db_path(), Path("C:\\temp\\custom.db"))

        env_clean = {"LOCALAPPDATA": "C:\\Users\\Demo\\AppData\\Local"}
        with patch.dict(os.environ, env_clean, clear=False):
            os.environ.pop("CAMPUSBANK_DB_PATH", None)
            with patch.object(sys, "frozen", True, create=True):
                resolved = database.resolve_default_db_path()
                self.assertEqual(
                    resolved,
                    Path("C:\\Users\\Demo\\AppData\\Local\\CampusBank\\campusbank.db"),
                )


class TestGuiNavigationAndTables(CampusBankTestCase):
    def test_auth_student_and_admin_navigation(self):
        acct = banking.register_student(
            "GUI001", "Gui Student", "B.Tech CSE", 1, "gui@example.com", "9876543210", "1234", 1200
        )
        banking.create_admin("guiadmin", "AdminSecretPass123")
        banking.create_fee("GUI001", "Hostel Fee", 400, "2020-01-10", admin_username="guiadmin")
        banking.add_expense("GUI001", "Food", 120, "Cafeteria")
        banking.set_budget("GUI001", "OVERALL", 130)
        banking.set_budget("GUI001", "Food", 100)

        try:
            app = gui.CampusBankApp()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
            return

        app.withdraw()
        try:
            # Auth portal tabs
            portal = app._active_view
            for tab in ["student_login", "register", "admin_login"]:
                portal.show_tab(tab)
                app.update_idletasks()

            # Student dashboard 7 sidebar sections
            student = banking.authenticate_student(acct, "1234")
            app.open_student_dashboard(student)
            s_view = app._active_view
            for key, _label in STUDENT_NAV:
                s_view.select(key)
                app.update_idletasks()

            # Verify no internal IDs are exposed in student DataTables across all student views
            def collect_tables(widget):
                found = []
                if isinstance(widget, DataTable):
                    found.append(widget)
                for ch in widget.winfo_children():
                    found.extend(collect_tables(ch))
                return found

            for tab_key in ["overview", "banking", "services", "expenses", "statements"]:
                s_view.select(tab_key)
                app.update_idletasks()
                for tbl in collect_tables(s_view):
                    col_keys = {c[0] for c in tbl.columns}
                    self.assertNotIn("transaction_id", col_keys)
                    self.assertNotIn("payment_id", col_keys)
                    self.assertNotIn("expense_id", col_keys)
                    if "amount" in col_keys:
                        tbl.sort_by("amount")
                        tbl.sort_by("amount")

            # Admin dashboard 7 sidebar sections
            app.open_admin_dashboard("guiadmin")
            a_view = app._active_view
            for key, _label in ADMIN_NAV:
                a_view.select(key)
                app.update_idletasks()
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
