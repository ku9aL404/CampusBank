"""Modern Admin Dashboard with 7-section sidebar navigation and live DB metrics."""
from datetime import datetime
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import database
from banking import (
    admin_expense_report,
    admin_statistics,
    all_transactions,
    create_admin_backup,
    create_fee,
    export_csv,
    inspect_backup_file,
    list_all_fees,
    list_audit_logs,
    list_students,
    parse_whole_amount,
    restore_admin_backup,
    set_account_status,
    update_fee,
)
from ui_theme import (
    BG,
    BORDER,
    ERROR,
    ERROR_SOFT,
    FONT_FAMILY,
    INDIGO,
    INDIGO_SOFT,
    MUTED,
    NAVY,
    RoundedCard,
    ScrollablePage,
    SidebarShell,
    StatCard,
    SUCCESS,
    TEXT,
    WARNING,
    WHITE,
    DataTable,
    confirm_action,
    format_rupees,
    make_button,
    status_badge,
)

ADMIN_NAV = [
    ("overview", "Overview"),
    ("students", "Students & Accounts"),
    ("transactions", "Transactions"),
    ("fees", "College Fees"),
    ("expenses", "Expense Reports"),
    ("audit", "Audit Logs"),
    ("settings", "Settings"),
]

TX_FILTER_OPTIONS = [
    "ALL",
    "DEPOSIT",
    "WITHDRAWAL",
    "TRANSFER_IN",
    "TRANSFER_OUT",
    "COLLEGE_FEE",
    "OPENING_DEPOSIT",
]


class AdminDashboardView(SidebarShell):
    """Seven-section college administrator dashboard."""

    def __init__(self, parent: tk.Misc, username: str, on_logout):
        self.username = username
        self._current_page = "overview"
        self._prefill_fee_student = ""
        self._logout_cb = on_logout

        super().__init__(
            parent,
            role_label="Administrator Portal",
            user_title=username,
            user_subtitle="College Financial Admin",
            nav_items=ADMIN_NAV,
            on_navigate=self._navigate,
            on_logout=self._confirm_logout,
            on_refresh=self.refresh_current,
        )
        self.select("overview")

    def _confirm_logout(self) -> None:
        if confirm_action(
            self,
            "Sign Out",
            "End the current administrator session?",
            confirm_text="Logout",
        ):
            self._logout_cb()

    def refresh_current(self) -> None:
        self._navigate(self._current_page)

    def _clear_content(self) -> ScrollablePage:
        for child in self.content_host.winfo_children():
            child.destroy()
        page = ScrollablePage(self.content_host, bg=BG)
        page.pack(fill="both", expand=True)
        return page

    def _navigate(self, key: str) -> None:
        self._current_page = key
        page = self._clear_content()
        body = tk.Frame(page.inner, bg=BG, padx=24, pady=20)
        body.pack(fill="both", expand=True)

        builders = {
            "overview": ("Overview", "Live college banking metrics queried directly from SQLite", self._build_overview),
            "students": ("Students & Accounts", "Search, inspect, and manage account statuses", self._build_students),
            "transactions": ("Transactions", "Monitor all student financial activity", self._build_transactions),
            "fees": ("College Fees", "Assign college fees and monitor payment status", self._build_fees),
            "expenses": ("Expense Reports", "College-wide student spending analytics", self._build_expenses),
            "audit": ("Audit Logs", "Administrative action trail with timestamps and actor identity", self._build_audit),
            "settings": ("Settings", "Administrator session and database settings", self._build_settings),
        }
        title, subtitle, builder = builders[key]
        self.set_header(title, subtitle)
        builder(body)

    # ------------------------------------------------------------------ Overview
    def _build_overview(self, root: tk.Frame) -> None:
        stats = admin_statistics()

        cards = [
            ("TOTAL STUDENTS", str(stats["total_students"]), "Registered student profiles", INDIGO),
            ("TOTAL ACCOUNTS", str(stats["total_accounts"]), "Issued bank accounts", NAVY),
            ("ACTIVE ACCOUNTS", str(stats["active_accounts"]), "Enabled for transactions", SUCCESS),
            ("BLOCKED ACCOUNTS", str(stats["blocked_accounts"]), "Restricted from transacting", ERROR),
            ("MONTHLY TRANSACTIONS", str(stats["monthly_transactions"]), f"Today: {stats['today_transactions']}", INDIGO),
            (
                "PENDING COLLEGE FEES",
                str(stats["pending_fees"]),
                f"Total due: {format_rupees(stats['pending_fees_amount'])}",
                WARNING,
            ),
            (
                "TOTAL ACCOUNT BALANCE",
                format_rupees(stats["total_balances"]),
                "Combined simulated deposits",
                SUCCESS,
            ),
        ]

        row1 = tk.Frame(root, bg=BG)
        row1.pack(fill="x", pady=(0, 12))
        for i in range(4):
            row1.columnconfigure(i, weight=1, uniform="adm_r1")
            title, val, sub, accent = cards[i]
            StatCard(row1, title, val, subtitle=sub, accent=accent).grid(
                row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0 if i == 3 else 6)
            )

        row2 = tk.Frame(root, bg=BG)
        row2.pack(fill="x", pady=(0, 16))
        for i in range(3):
            row2.columnconfigure(i, weight=1, uniform="adm_r2")
            title, val, sub, accent = cards[4 + i]
            StatCard(row2, title, val, subtitle=sub, accent=accent).grid(
                row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0 if i == 2 else 6)
            )

        # Quick Actions
        action_card = RoundedCard(root, padding=16, radius=12)
        action_card.pack(fill="x", pady=(0, 16))
        bar = tk.Frame(action_card.body, bg=WHITE)
        bar.pack(fill="x")
        tk.Label(
            bar, text="Quick Admin Actions", bg=WHITE, fg=NAVY, font=(FONT_FAMILY, 11, "bold")
        ).pack(side="left", padx=(0, 16))
        make_button(
            bar, "Manage Students", lambda: self.select("students"), variant="primary", padx=12, pady=6, font_size=9
        ).pack(side="left", padx=(0, 8))
        make_button(
            bar, "Assign Fee", lambda: self.select("fees"), variant="subtle", padx=12, pady=6, font_size=9
        ).pack(side="left", padx=(0, 8))
        make_button(
            bar, "Expense Report", lambda: self.select("expenses"), variant="secondary", padx=12, pady=6, font_size=9
        ).pack(side="left")

        # Latest Transactions snapshot
        tx_card = RoundedCard(root, padding=20, radius=12)
        tx_card.pack(fill="x")
        hdr = tk.Frame(tx_card.body, bg=WHITE)
        hdr.pack(fill="x", pady=(0, 10))
        tk.Label(
            hdr, text="Latest Transactions Across Campus", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 12, "bold"),
        ).pack(side="left")
        make_button(
            hdr, "View All", lambda: self.select("transactions"),
            variant="secondary", padx=10, pady=4, font_size=8,
        ).pack(side="right")

        table = DataTable(
            tx_card.body,
            columns=[
                ("transaction_id", "ID", 65),
                ("created_at", "Date / Time", 145),
                ("account_number", "Account", 115),
                ("name", "Student", 150),
                ("transaction_type", "Type", 125),
                ("amount", "Amount", 105),
                ("note", "Note", 180),
            ],
            show_search=False,
            height=7,
            empty_text="No transactions recorded yet.",
        )
        table.pack(fill="x")
        table.set_rows(all_transactions(limit=8))

    # ------------------------------------------------------------------ Students & Accounts
    def _build_students(self, root: tk.Frame) -> None:
        selected_card = RoundedCard(root, padding=16, radius=12)
        selected_card.pack(fill="x", pady=(0, 16))

        sel_row = tk.Frame(selected_card.body, bg=WHITE)
        sel_row.pack(fill="x")
        sel_info = tk.Label(
            sel_row,
            text="Select a student row below to manage account status or assign a fee.",
            bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 10), anchor="w",
        )
        sel_info.pack(side="left", fill="x", expand=True)

        action_btns = tk.Frame(sel_row, bg=WHITE)
        action_btns.pack(side="right")

        table_card = RoundedCard(root, padding=20, radius=12)
        table_card.pack(fill="x")

        table = DataTable(
            table_card.body,
            columns=[
                ("student_id", "Student ID", 105),
                ("name", "Name", 150),
                ("course", "Course", 110),
                ("year", "Yr", 45),
                ("account_number", "Account", 115),
                ("balance", "Balance", 110),
                ("status", "Status", 90),
                ("email", "Email", 170),
            ],
            filter_options=["ALL", "ACTIVE", "BLOCKED", "CLOSED"],
            filter_label="Status:",
            height=13,
            empty_text="No student accounts match your filter.",
        )
        table.set_filter_key("status")
        table.pack(fill="both", expand=True)

        def on_row_select(row: dict | None) -> None:
            if not row:
                sel_info.configure(
                    text="Select a student row below to manage account status or assign a fee.",
                    fg=MUTED,
                )
                return
            sel_info.configure(
                text=(
                    f"Selected: {row['name']} ({row['student_id']})  •  "
                    f"{row['account_number']}  •  Balance {format_rupees(row['balance'])}  •  {row['status']}"
                ),
                fg=NAVY,
            )

        table._on_select = on_row_select

        def change_status(new_status: str) -> None:
            row = table.selected_row()
            if not row:
                messagebox.showwarning("Select Student", "Select a student row first.", parent=self)
                return
            if row["status"] == new_status:
                messagebox.showinfo("No Change", f"Account is already {new_status}.", parent=self)
                return
            if not confirm_action(
                self,
                f"Set Account {new_status}",
                f"Change account status for {row['name']}?",
                [
                    ("Account", row["account_number"]),
                    ("Current Status", row["status"]),
                    ("New Status", new_status),
                ],
                confirm_text=f"Mark {new_status}",
                danger=new_status in {"BLOCKED", "CLOSED"},
            ):
                return
            try:
                set_account_status(row["account_number"], new_status, admin_username=self.username)
                self.refresh_current()
                messagebox.showinfo(
                    "Status Updated",
                    f"{row['account_number']} is now {new_status}.",
                    parent=self,
                )
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                messagebox.showerror("Update Failed", str(exc), parent=self)

        def assign_fee_shortcut() -> None:
            row = table.selected_row()
            if not row:
                messagebox.showwarning("Select Student", "Select a student row first.", parent=self)
                return
            self._prefill_fee_student = row["student_id"]
            self.select("fees")

        make_button(action_btns, "Activate", lambda: change_status("ACTIVE"), variant="success", padx=10, pady=5, font_size=9).pack(side="left", padx=(0, 6))
        make_button(action_btns, "Block", lambda: change_status("BLOCKED"), variant="danger", padx=10, pady=5, font_size=9).pack(side="left", padx=(0, 6))
        make_button(action_btns, "Close", lambda: change_status("CLOSED"), variant="secondary", padx=10, pady=5, font_size=9).pack(side="left", padx=(0, 6))
        make_button(action_btns, "Assign Fee", assign_fee_shortcut, variant="subtle", padx=10, pady=5, font_size=9).pack(side="left")

        table.set_rows(list_students())

    # ------------------------------------------------------------------ Transactions
    def _build_transactions(self, root: tk.Frame) -> None:
        card = RoundedCard(root, padding=20, radius=12)
        card.pack(fill="x")
        tk.Label(
            card.body, text="All System Transactions", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        rows = all_transactions(limit=500)
        table = DataTable(
            card.body,
            columns=[
                ("transaction_id", "ID", 65),
                ("created_at", "Date / Time", 145),
                ("account_number", "Account", 115),
                ("name", "Student", 140),
                ("transaction_type", "Type", 125),
                ("amount", "Amount", 100),
                ("balance_after", "Balance After", 115),
                ("related_account", "Related", 110),
                ("note", "Note", 170),
            ],
            filter_options=TX_FILTER_OPTIONS,
            filter_label="Type:",
            height=15,
            empty_text="No transactions found.",
        )
        table.set_filter_key("transaction_type")
        table.pack(fill="both", expand=True)
        table.set_rows(rows)

        def export_all_tx():
            if not rows:
                messagebox.showinfo("No Data", "No transactions to export.", parent=self)
                return
            path = filedialog.asksaveasfilename(
                parent=self,
                title="Export All Transactions CSV",
                defaultextension=".csv",
                initialfile="campusbank_all_transactions.csv",
                filetypes=[("CSV files", "*.csv")],
            )
            if not path:
                return
            try:
                export_csv(
                    path,
                    ["ID", "Date/Time", "Account", "Student ID", "Student Name", "Type", "Amount (INR)", "Balance After (INR)", "Related Account", "Note"],
                    rows,
                    ["transaction_id", "created_at", "account_number", "student_id", "name", "transaction_type", "amount", "balance_after", "related_account", "note"],
                )
            except OSError as exc:
                messagebox.showerror("Export Failed", str(exc), parent=self)
                return
            messagebox.showinfo("Exported", f"Transactions saved to:\n{path}", parent=self)

        make_button(
            table.toolbar_extra, "Export CSV", export_all_tx,
            variant="secondary", padx=10, pady=5, font_size=9,
        ).pack(side="left")

    # ------------------------------------------------------------------ College Fees
    def _build_fees(self, root: tk.Frame) -> None:
        students = list_students()
        student_ids = [s["student_id"] for s in students]

        form_card = RoundedCard(root, padding=20, radius=12)
        form_card.pack(fill="x", pady=(0, 16))
        tk.Label(
            form_card.body, text="Assign New College Fee", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        err = tk.Label(
            form_card.body, text="", bg=ERROR_SOFT, fg=ERROR,
            font=(FONT_FAMILY, 9, "bold"), anchor="w", padx=10, pady=6,
        )

        grid = tk.Frame(form_card.body, bg=WHITE)
        grid.pack(fill="x")
        for i in range(4):
            grid.columnconfigure(i, weight=1)

        tk.Label(grid, text="Student ID", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").grid(row=0, column=0, sticky="w", padx=(0, 8))
        tk.Label(grid, text="Fee Type", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").grid(row=0, column=1, sticky="w", padx=8)
        tk.Label(grid, text="Amount (whole ₹)", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").grid(row=0, column=2, sticky="w", padx=8)
        tk.Label(grid, text="Due Date (YYYY-MM-DD, opt.)", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").grid(row=0, column=3, sticky="w", padx=(8, 0))

        sid_combo = ttk.Combobox(grid, values=student_ids)
        if self._prefill_fee_student:
            sid_combo.set(self._prefill_fee_student)
        elif student_ids:
            sid_combo.set(student_ids[0])
        sid_combo.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(4, 10))

        type_entry = ttk.Entry(grid)
        type_entry.grid(row=1, column=1, sticky="ew", padx=8, pady=(4, 10))

        amt_entry = ttk.Entry(grid)
        amt_entry.grid(row=1, column=2, sticky="ew", padx=8, pady=(4, 10))

        due_entry = ttk.Entry(grid)
        due_entry.grid(row=1, column=3, sticky="ew", padx=(8, 0), pady=(4, 10))

        def create_new_fee():
            err.pack_forget()
            try:
                sid = sid_combo.get().strip().upper()
                fee_type = type_entry.get().strip()
                amount = parse_whole_amount(amt_entry.get(), "Fee amount")
                due = due_entry.get().strip()
                if not fee_type:
                    raise ValueError("Enter a fee type.")
                if not confirm_action(
                    self,
                    "Confirm Fee Assignment",
                    "Assign this college fee record to the selected student?",
                    [
                        ("Student ID", sid),
                        ("Fee Type", fee_type),
                        ("Amount", format_rupees(amount)),
                        ("Due Date", due or "Not specified"),
                    ],
                    confirm_text="Assign Fee",
                ):
                    return
                payment_id = create_fee(
                    sid, fee_type, amount, due, admin_username=self.username
                )
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                err.configure(text=str(exc))
                err.pack(fill="x", pady=(0, 8), before=grid)
                return
            self._prefill_fee_student = ""
            self.refresh_current()
            messagebox.showinfo(
                "Fee Assigned",
                f"Fee record #{payment_id} assigned to {sid}.",
                parent=self,
            )

        make_button(form_card.body, "Assign Fee Record", create_new_fee, variant="primary").pack(anchor="w")

        list_card = RoundedCard(root, padding=20, radius=12)
        list_card.pack(fill="x")
        tk.Label(
            list_card.body, text="College Fee Records", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        table = DataTable(
            list_card.body,
            columns=[
                ("payment_id", "Fee ID", 70),
                ("student_id", "Student ID", 105),
                ("name", "Student Name", 150),
                ("payment_type", "Fee Type", 170),
                ("amount", "Amount", 105),
                ("status", "Status", 95),
                ("due_date", "Due Date", 110),
                ("paid_at", "Paid At", 155),
            ],
            filter_options=["ALL", "PENDING", "PAID"],
            filter_label="Status:",
            height=11,
            empty_text="No college fee records found.",
        )
        table.set_filter_key("status")
        table.pack(fill="both", expand=True)
        table.set_rows(list_all_fees())

        def edit_selected_fee():
            row = table.selected_row()
            if not row:
                messagebox.showwarning("Select Fee", "Select a fee record first.", parent=self)
                return
            if row["status"] == "PAID":
                messagebox.showinfo("Locked", "Paid fee records cannot be edited.", parent=self)
                return
            self._open_edit_fee_modal(row)

        make_button(
            table.toolbar_extra, "Edit Selected Fee", edit_selected_fee,
            variant="subtle", padx=10, pady=5, font_size=9,
        ).pack(side="left")

    def _open_edit_fee_modal(self, row: dict) -> None:
        win = tk.Toplevel(self)
        win.title(f"Edit Fee #{row['payment_id']}")
        win.configure(bg=BG)
        win.resizable(False, False)

        card = tk.Frame(win, bg=WHITE, highlightbackground=BORDER, highlightthickness=1, padx=24, pady=20)
        card.pack(fill="both", expand=True, padx=16, pady=16)

        tk.Label(
            card, text=f"Modify Fee for {row['name']} ({row['student_id']})",
            bg=WHITE, fg=NAVY, font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        err = tk.Label(card, text="", bg=ERROR_SOFT, fg=ERROR, font=(FONT_FAMILY, 9, "bold"), anchor="w", padx=10, pady=6)

        first_lbl = tk.Label(card, text="Fee Type", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w")
        first_lbl.pack(fill="x")
        t_e = ttk.Entry(card, width=38)
        t_e.insert(0, row["payment_type"])
        t_e.pack(fill="x", pady=(3, 8))

        tk.Label(card, text="Amount (whole ₹)", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x")
        a_e = ttk.Entry(card, width=38)
        a_e.insert(0, str(row["amount"]))
        a_e.pack(fill="x", pady=(3, 8))

        tk.Label(card, text="Due Date (YYYY-MM-DD, optional)", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x")
        d_e = ttk.Entry(card, width=38)
        d_e.insert(0, row.get("due_date") or "")
        d_e.pack(fill="x", pady=(3, 14))

        def save_changes():
            err.pack_forget()
            try:
                amt = parse_whole_amount(a_e.get(), "Fee amount")
                update_fee(
                    row["payment_id"], t_e.get(), amt, d_e.get(), admin_username=self.username
                )
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                err.configure(text=str(exc))
                err.pack(fill="x", pady=(0, 8), before=first_lbl)
                return
            win.destroy()
            self.refresh_current()
            messagebox.showinfo("Fee Updated", f"Fee #{row['payment_id']} updated and logged.", parent=self)

        btns = tk.Frame(card, bg=WHITE)
        btns.pack(fill="x")
        make_button(btns, "Cancel", win.destroy, variant="secondary").pack(side="right", padx=(8, 0))
        make_button(btns, "Save Changes", save_changes, variant="primary").pack(side="right")

        win.update_idletasks()
        root = self.winfo_toplevel()
        x = root.winfo_rootx() + max(20, (root.winfo_width() - win.winfo_width()) // 2)
        y = root.winfo_rooty() + max(20, (root.winfo_height() - win.winfo_height()) // 2)
        win.geometry(f"+{x}+{y}")
        win.transient(root)
        win.grab_set()

    # ------------------------------------------------------------------ Expense Reports
    def _build_expenses(self, root: tk.Frame) -> None:
        target_month = getattr(self, "_admin_expense_month", "")
        ctrl = RoundedCard(root, padding=16, radius=12)
        ctrl.pack(fill="x", pady=(0, 16))
        row = tk.Frame(ctrl.body, bg=WHITE)
        row.pack(fill="x")
        tk.Label(
            row, text="Filter Month (YYYY-MM, blank = all):", bg=WHITE, fg=TEXT,
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(side="left", padx=(0, 8))
        month_e = ttk.Entry(row, width=14)
        month_e.insert(0, target_month)
        month_e.pack(side="left", padx=(0, 8))

        try:
            report = admin_expense_report(month=target_month)
        except ValueError:
            report = admin_expense_report()

        def apply_month():
            val = month_e.get().strip()
            try:
                admin_expense_report(month=val)
            except ValueError as exc:
                messagebox.showerror("Invalid Month", str(exc), parent=self)
                return
            self._admin_expense_month = val
            self.refresh_current()

        def export_rep_csv():
            if not report["records"]:
                messagebox.showinfo("No Data", "No expense records to export.", parent=self)
                return
            path = filedialog.asksaveasfilename(
                parent=self,
                title="Export Admin Expense Report CSV",
                defaultextension=".csv",
                initialfile=f"admin_expenses_{report['month']}.csv",
                filetypes=[("CSV files", "*.csv")],
            )
            if not path:
                return
            try:
                export_csv(
                    path,
                    ["Expense ID", "Date/Time", "Student ID", "Student Name", "Course", "Category", "Amount (INR)", "Description"],
                    report["records"],
                    ["expense_id", "created_at", "student_id", "name", "course", "category", "amount", "description"],
                )
            except OSError as exc:
                messagebox.showerror("Export Failed", str(exc), parent=self)
                return
            messagebox.showinfo("Exported", f"Expense report saved to:\n{path}", parent=self)

        make_button(row, "Apply", apply_month, variant="primary", padx=12, pady=6, font_size=9).pack(side="left")
        make_button(row, "Export CSV", export_rep_csv, variant="secondary", padx=12, pady=6, font_size=9).pack(side="right")

        kpi = tk.Frame(root, bg=BG)
        kpi.pack(fill="x", pady=(0, 16))
        for i in range(3):
            kpi.columnconfigure(i, weight=1, uniform="adm_exp")

        top_cat = report["by_category"][0]["category"] if report["by_category"] else "None"
        StatCard(kpi, "TOTAL STUDENT EXPENSES", format_rupees(report["total"]), subtitle=f"Period: {report['month']}", accent=INDIGO).grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        StatCard(kpi, "RECORDED ENTRIES", str(report["count"]), subtitle="Logged personal expenses", accent=NAVY).grid(row=0, column=1, sticky="nsew", padx=4)
        StatCard(kpi, "TOP CATEGORY", top_cat, subtitle="Highest aggregate spending", accent=SUCCESS).grid(row=0, column=2, sticky="nsew", padx=(8, 0))

        table_card = RoundedCard(root, padding=20, radius=12)
        table_card.pack(fill="x")
        tk.Label(
            table_card.body, text="Student Expense Entries", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))
        table = DataTable(
            table_card.body,
            columns=[
                ("created_at", "Date / Time", 145),
                ("student_id", "Student ID", 100),
                ("name", "Student Name", 145),
                ("course", "Course", 100),
                ("category", "Category", 120),
                ("amount", "Amount", 100),
                ("description", "Description", 200),
            ],
            height=12,
            empty_text="No student expenses recorded for this period.",
        )
        table.pack(fill="both", expand=True)
        table.set_rows(report["records"])

    # ------------------------------------------------------------------ Audit Logs
    def _build_audit(self, root: tk.Frame) -> None:
        card = RoundedCard(root, padding=20, radius=12)
        card.pack(fill="x")
        tk.Label(
            card.body, text="Administrative Activity & Audit Logs", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        rows = list_audit_logs(limit=400)
        table = DataTable(
            card.body,
            columns=[
                ("log_id", "Log ID", 65),
                ("created_at", "Timestamp", 145),
                ("admin_username", "Admin", 120),
                ("action", "Action", 175),
                ("target_type", "Target", 90),
                ("target_id", "Target ID", 105),
                ("details", "Details", 270),
            ],
            filter_options=[
                "ALL",
                "ACCOUNT_STATUS_CHANGED",
                "FEE_CREATED",
                "FEE_UPDATED",
                "BACKUP_CREATED",
                "BACKUP_RESTORED",
            ],
            filter_label="Action:",
            height=15,
            empty_text="No administrative audit events recorded yet.",
        )
        table.set_filter_key("action")
        table.pack(fill="both", expand=True)
        table.set_rows(rows)

        def export_logs_csv():
            if not rows:
                messagebox.showinfo("No Data", "No audit logs to export.", parent=self)
                return
            path = filedialog.asksaveasfilename(
                parent=self,
                title="Export Audit Logs CSV",
                defaultextension=".csv",
                initialfile="campusbank_audit_logs.csv",
                filetypes=[("CSV files", "*.csv")],
            )
            if not path:
                return
            try:
                export_csv(
                    path,
                    ["Log ID", "Timestamp", "Admin", "Action", "Target Type", "Target ID", "Details"],
                    rows,
                    ["log_id", "created_at", "admin_username", "action", "target_type", "target_id", "details"],
                )
            except OSError as exc:
                messagebox.showerror("Export Failed", str(exc), parent=self)
                return
            messagebox.showinfo("Exported", f"Audit logs saved to:\n{path}", parent=self)

        make_button(
            table.toolbar_extra, "Export CSV", export_logs_csv,
            variant="secondary", padx=10, pady=5, font_size=9,
        ).pack(side="left")

    # ------------------------------------------------------------------ Settings & Backup/Restore
    def _build_settings(self, root: tk.Frame) -> None:
        session_card = RoundedCard(root, padding=20, radius=12)
        session_card.pack(fill="x", pady=(0, 16))
        tk.Label(
            session_card.body, text="Administrator Session & Storage", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 12))

        for label, val in [
            ("Signed-in Admin", self.username),
            ("SQLite Database Path", str(database.DB_PATH)),
            ("Journal Mode", "WAL (Write-Ahead Logging)"),
        ]:
            row = tk.Frame(session_card.body, bg=WHITE, pady=6)
            row.pack(fill="x")
            tk.Label(row, text=label, bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9)).pack(side="left")
            tk.Label(row, text=val, bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold")).pack(side="right")
            tk.Frame(session_card.body, bg=BORDER, height=1).pack(fill="x")

        make_button(session_card.body, "Sign Out", self._confirm_logout, variant="danger").pack(
            anchor="w", pady=(14, 0)
        )

        # Database Backup & Restore
        backup_card = RoundedCard(root, padding=20, radius=12)
        backup_card.pack(fill="x")
        tk.Label(
            backup_card.body, text="Database Backup & Restore", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 6))
        tk.Label(
            backup_card.body,
            text=(
                "Backups use SQLite's online backup API for WAL-safe consistency. "
                "Restoring validates integrity and tables first and saves an automatic pre-restore snapshot."
            ),
            bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9), wraplength=760, justify="left", anchor="w",
        ).pack(fill="x", pady=(0, 14))

        def create_db_backup():
            default_name = f"campusbank_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
            path = filedialog.asksaveasfilename(
                parent=self,
                title="Save CampusBank Database Backup",
                defaultextension=".db",
                initialfile=default_name,
                filetypes=[("SQLite Database", "*.db"), ("All Files", "*.*")],
            )
            if not path:
                return
            try:
                saved = create_admin_backup(path, admin_username=self.username)
                messagebox.showinfo("Backup Created", f"Verified backup saved to:\n{saved}", parent=self)
            except Exception as exc:
                messagebox.showerror("Backup Failed", str(exc), parent=self)

        def restore_db_backup():
            path = filedialog.askopenfilename(
                parent=self,
                title="Select CampusBank Backup File to Restore",
                filetypes=[("SQLite Database", "*.db"), ("All Files", "*.*")],
            )
            if not path:
                return
            try:
                summary = inspect_backup_file(path)
            except Exception as exc:
                messagebox.showerror("Invalid Backup File", str(exc), parent=self)
                return

            if not confirm_action(
                self,
                "Confirm Database Restore",
                "Restore this validated backup? A safety snapshot of your current database will be saved first.",
                [
                    ("Students", str(summary["students"])),
                    ("Accounts", str(summary["accounts"])),
                    ("Transactions", str(summary["transactions"])),
                    ("College Fees", str(summary["college_payments"])),
                    ("Expenses", str(summary["expenses"])),
                ],
                confirm_text="Restore Database",
                danger=True,
            ):
                return
            try:
                result = restore_admin_backup(path, admin_username=self.username)
                self.refresh_current()
                messagebox.showinfo(
                    "Database Restored",
                    (
                        f"Database restored successfully.\n"
                        f"Safety snapshot: {result.get('safety_backup') or 'N/A'}"
                    ),
                    parent=self,
                )
            except Exception as exc:
                messagebox.showerror("Restore Failed", str(exc), parent=self)

        btns = tk.Frame(backup_card.body, bg=WHITE)
        btns.pack(fill="x")
        make_button(btns, "Create Backup...", create_db_backup, variant="primary").pack(side="left", padx=(0, 10))
        make_button(btns, "Validate & Restore Backup...", restore_db_backup, variant="danger").pack(side="left")
