"""Modern Student Dashboard with 7-section sidebar navigation."""
from datetime import datetime
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from banking import (
    add_expense,
    budget_status,
    change_pin,
    delete_budget,
    deposit,
    expense_summary,
    export_csv,
    export_statement_pdf,
    fee_reminders,
    get_account,
    get_student_preferences,
    get_transaction_receipt,
    list_expenses,
    list_fees,
    parse_whole_amount,
    pay_fee,
    set_budget,
    student_overview_data,
    student_statement,
    transaction_history,
    transfer,
    update_student_preferences,
    update_student_profile,
    withdraw,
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
    SUCCESS_SOFT,
    TEXT,
    WARNING,
    WARNING_SOFT,
    WHITE,
    DataTable,
    confirm_action,
    format_rupees,
    make_button,
    show_receipt_dialog,
    status_badge,
)

STUDENT_NAV = [
    ("overview", "Overview"),
    ("account", "My Account"),
    ("banking", "Banking"),
    ("services", "Campus Services"),
    ("expenses", "Expenses"),
    ("statements", "Statements"),
    ("settings", "Settings"),
]

EXPENSE_CATEGORIES = [
    "Food",
    "Transport",
    "Books & Supplies",
    "Hostel & Rent",
    "College",
    "Utilities",
    "Other",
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


class StudentDashboardView(SidebarShell):
    """Seven-section student banking dashboard."""

    def __init__(self, parent: tk.Misc, student: dict, on_logout):
        self.student = dict(student)
        self.account_number = self.student["account_number"]
        self.student_id = self.student["student_id"]
        self._current_page = "overview"
        self._banking_mode = "deposit"
        self._logout_cb = on_logout

        super().__init__(
            parent,
            role_label="Student Portal",
            user_title=self.student["name"],
            user_subtitle=f"{self.account_number}  •  {self.student['course']}",
            nav_items=STUDENT_NAV,
            on_navigate=self._navigate,
            on_logout=self._confirm_logout,
            on_refresh=self.refresh_current,
        )
        self.select("overview")

    def _confirm_logout(self) -> None:
        if confirm_action(
            self,
            "Sign Out",
            "Are you sure you want to log out of your CampusBank student session?",
            confirm_text="Logout",
        ):
            self.master_logout()

    def set_logout_handler(self, callback) -> None:
        self._logout_cb = callback

    def master_logout(self) -> None:
        if hasattr(self, "_logout_cb") and self._logout_cb:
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
            "overview": ("Overview", "Your balance, spending snapshot, and recent activity", self._build_overview),
            "account": ("My Account", "Student profile and account credentials", self._build_account),
            "banking": ("Banking", "Deposits, withdrawals, peer transfers, and history", self._build_banking),
            "services": ("Campus Services", "College fees and simulated fee payments", self._build_services),
            "expenses": ("Expenses", "Track personal spending by category", self._build_expenses),
            "statements": ("Statements", "Monthly account summary and CSV export", self._build_statements),
            "settings": ("Settings", "Security preferences and session controls", self._build_settings),
        }
        title, subtitle, builder = builders[key]
        self.set_header(title, subtitle)
        builder(body)

    # ------------------------------------------------------------------ Overview
    def _build_overview(self, root: tk.Frame) -> None:
        data = student_overview_data(self.account_number)
        acct = data["account"]
        spending = data["expense_summary"]
        reminders = data["fee_reminders"]
        budgets = data["budget_status"]
        prefs = data["preferences"]
        pending_fees = data["pending_fees"]

        # Welcome row
        welcome_card = RoundedCard(root, padding=18, radius=12)
        welcome_card.pack(fill="x", pady=(0, 14))
        top_row = tk.Frame(welcome_card.body, bg=WHITE)
        top_row.pack(fill="x")
        left = tk.Frame(top_row, bg=WHITE)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(
            left,
            text=f"Welcome back, {acct['name']}",
            bg=WHITE,
            fg=NAVY,
            font=(FONT_FAMILY, 15, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            left,
            text=f"Account {acct['account_number']}  •  {acct['course']} (Year {acct['year']})",
            bg=WHITE,
            fg=MUTED,
            font=(FONT_FAMILY, 9),
            anchor="w",
        ).pack(fill="x", pady=(2, 0))
        status_badge(top_row, acct["status"]).pack(side="right", anchor="n")

        # Contextual alerts strip (fee reminders, budget warnings, low balance)
        alerts: list[tuple[str, bool]] = []
        for msg in reminders["alerts"]:
            alerts.append((f"Fee Reminder: {msg}", bool(reminders["overdue"])))
        for msg in budgets["warnings"]:
            alerts.append((f"Budget Alert: {msg}", "exceeded" in msg.lower()))
        if acct["balance"] < prefs["low_balance_alert"]:
            alerts.append(
                (
                    f"Low Balance Notice: Available balance ({format_rupees(acct['balance'])}) is below "
                    f"your {format_rupees(prefs['low_balance_alert'])} alert threshold.",
                    False,
                )
            )
        if alerts:
            alert_box = tk.Frame(root, bg=BG)
            alert_box.pack(fill="x", pady=(0, 14))
            for text_msg, is_urgent in alerts[:3]:
                bg_c = ERROR_SOFT if is_urgent else WARNING_SOFT
                fg_c = ERROR if is_urgent else WARNING
                tk.Label(
                    alert_box,
                    text=text_msg,
                    bg=bg_c,
                    fg=fg_c,
                    font=(FONT_FAMILY, 9, "bold"),
                    anchor="w",
                    padx=14,
                    pady=8,
                ).pack(fill="x", pady=(0, 4))

        # Balance + quick shortcuts + KPI cards
        kpi_grid = tk.Frame(root, bg=BG)
        kpi_grid.pack(fill="x", pady=(0, 16))
        for i in range(3):
            kpi_grid.columnconfigure(i, weight=1, uniform="ov_kpi")

        bal_card = RoundedCard(kpi_grid, padding=18, radius=12, bg=NAVY, border=NAVY)
        bal_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        tk.Label(
            bal_card.body, text="AVAILABLE BALANCE", bg=NAVY, fg="#94A3B8",
            font=(FONT_FAMILY, 8, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            bal_card.body, text=format_rupees(acct["balance"]), bg=NAVY, fg=WHITE,
            font=(FONT_FAMILY, 22, "bold"), anchor="w",
        ).pack(fill="x", pady=(4, 12))
        shortcuts = tk.Frame(bal_card.body, bg=NAVY)
        shortcuts.pack(fill="x")
        for mode, label in [("deposit", "Deposit"), ("withdraw", "Withdraw"), ("transfer", "Transfer")]:
            make_button(
                shortcuts,
                label,
                lambda m=mode: self._open_banking_mode(m),
                variant="primary" if mode == "deposit" else "subtle",
                padx=10,
                pady=5,
                font_size=8,
            ).pack(side="left", padx=(0, 6))

        spend_card = StatCard(
            kpi_grid,
            "MONTHLY SPENDING",
            format_rupees(spending["total"]),
            subtitle=f"{len(spending['categories'])} active categories in {spending['month']}",
            accent=INDIGO,
        )
        spend_card.grid(row=0, column=1, sticky="nsew", padx=5)

        fees_card = StatCard(
            kpi_grid,
            "UPCOMING COLLEGE FEES",
            format_rupees(data["pending_fees_total"]),
            subtitle=f"{len(pending_fees)} pending fee item(s)",
            accent=WARNING if pending_fees else SUCCESS,
        )
        fees_card.grid(row=0, column=2, sticky="nsew", padx=(10, 0))

        # Middle split: Category Breakdown + Upcoming Fees
        mid = tk.Frame(root, bg=BG)
        mid.pack(fill="x", pady=(0, 16))
        mid.columnconfigure(0, weight=1, uniform="ov_mid")
        mid.columnconfigure(1, weight=1, uniform="ov_mid")

        cat_card = RoundedCard(mid, padding=18, radius=12)
        cat_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        cat_hdr = tk.Frame(cat_card.body, bg=WHITE)
        cat_hdr.pack(fill="x", pady=(0, 10))
        tk.Label(
            cat_hdr, text="Expense Category Breakdown", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 12, "bold"),
        ).pack(side="left")
        make_button(
            cat_hdr, "Manage", lambda: self.select("expenses"),
            variant="secondary", padx=10, pady=4, font_size=8,
        ).pack(side="right")
        self._render_category_bars(cat_card.body, spending)

        fee_card = RoundedCard(mid, padding=18, radius=12)
        fee_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        fee_hdr = tk.Frame(fee_card.body, bg=WHITE)
        fee_hdr.pack(fill="x", pady=(0, 10))
        tk.Label(
            fee_hdr, text="Upcoming College Fees", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 12, "bold"),
        ).pack(side="left")
        make_button(
            fee_hdr, "Pay Fees", lambda: self.select("services"),
            variant="secondary", padx=10, pady=4, font_size=8,
        ).pack(side="right")

        if not pending_fees:
            tk.Label(
                fee_card.body,
                text="All assigned college fees are settled.",
                bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 10), pady=24,
            ).pack(fill="x")
        else:
            for fee in pending_fees[:4]:
                row = tk.Frame(fee_card.body, bg=BG, padx=12, pady=9)
                row.pack(fill="x", pady=4)
                tk.Label(
                    row, text=fee["payment_type"], bg=BG, fg=TEXT,
                    font=(FONT_FAMILY, 10, "bold"),
                ).pack(side="left")
                due = f"Due {fee['due_date']}" if fee.get("due_date") else "No due date"
                tk.Label(
                    row, text=f"  ({due})", bg=BG, fg=MUTED, font=(FONT_FAMILY, 8)
                ).pack(side="left")
                tk.Label(
                    row, text=format_rupees(fee["amount"]), bg=BG, fg=WARNING,
                    font=(FONT_FAMILY, 10, "bold"),
                ).pack(side="right", padx=(8, 0))
                urg = fee.get("urgency", "UPCOMING")
                if urg in {"OVERDUE", "DUE_SOON"}:
                    status_badge(
                        row,
                        "OVERDUE" if urg == "OVERDUE" else "DUE SOON",
                        status="OVERDUE" if urg == "OVERDUE" else "PENDING",
                    ).pack(side="right")

        # Bottom: Recent Transactions (No internal IDs shown)
        tx_card = RoundedCard(root, padding=18, radius=12)
        tx_card.pack(fill="x")
        tx_hdr = tk.Frame(tx_card.body, bg=WHITE)
        tx_hdr.pack(fill="x", pady=(0, 10))
        tk.Label(
            tx_hdr, text="Recent Transactions", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 12, "bold"),
        ).pack(side="left")
        make_button(
            tx_hdr, "View Full History", lambda: self.select("banking"),
            variant="secondary", padx=10, pady=4, font_size=8,
        ).pack(side="right")

        recent_table = DataTable(
            tx_card.body,
            columns=[
                ("created_at", "Date / Time", 150),
                ("transaction_type", "Type", 130),
                ("amount", "Amount", 110),
                ("balance_after", "Balance After", 120),
                ("related_account", "Counterparty", 120),
                ("note", "Note", 210),
            ],
            show_search=False,
            height=5,
            empty_text="No transactions yet. Use Deposit to add simulated funds.",
        )
        recent_table.pack(fill="x")
        recent_table.set_rows(data["recent_transactions"])

    def _open_banking_mode(self, mode: str) -> None:
        self._banking_mode = mode
        self.select("banking")

    def _render_category_bars(self, parent: tk.Misc, summary: dict) -> None:
        categories = summary["categories"]
        total = summary["total"]
        if not categories or total <= 0:
            tk.Label(
                parent,
                text="No expenses recorded this month.",
                bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 10), pady=24,
            ).pack(fill="x")
            return

        for item in categories[:5]:
            row = tk.Frame(parent, bg=WHITE)
            row.pack(fill="x", pady=5)
            top = tk.Frame(row, bg=WHITE)
            top.pack(fill="x")
            pct = int(round((item["total"] / total) * 100))
            tk.Label(
                top, text=item["category"], bg=WHITE, fg=TEXT,
                font=(FONT_FAMILY, 9, "bold"),
            ).pack(side="left")
            tk.Label(
                top, text=f"{format_rupees(item['total'])} ({pct}%)", bg=WHITE, fg=MUTED,
                font=(FONT_FAMILY, 9),
            ).pack(side="right")

            track = tk.Frame(row, bg="#E2E8F0", height=8)
            track.pack(fill="x", pady=(3, 0))
            track.pack_propagate(False)
            fill = tk.Frame(track, bg=INDIGO, height=8)
            fill.place(relx=0, rely=0, relwidth=max(0.04, item["total"] / total), relheight=1.0)

    # ------------------------------------------------------------------ My Account
    def _build_account(self, root: tk.Frame) -> None:
        acct = get_account(self.account_number)

        grid = tk.Frame(root, bg=BG)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="acct_col")
        grid.columnconfigure(1, weight=1, uniform="acct_col")

        profile = RoundedCard(grid, padding=20, radius=12)
        profile.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(
            profile.body, text="Student Information", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 12))

        for label, value in [
            ("Full Name", acct["name"]),
            ("Student ID", acct["student_id"]),
            ("Course", acct["course"]),
            ("Academic Year", f"Year {acct['year']}"),
            ("Email", acct["email"]),
            ("Phone", acct["phone"]),
        ]:
            self._kv_row(profile.body, label, value)

        account_card = RoundedCard(grid, padding=20, radius=12)
        account_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        hdr = tk.Frame(account_card.body, bg=WHITE)
        hdr.pack(fill="x", pady=(0, 12))
        tk.Label(
            hdr, text="Account Summary", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"),
        ).pack(side="left")
        status_badge(hdr, acct["status"]).pack(side="right")

        for label, value in [
            ("Account Number", acct["account_number"]),
            ("Available Balance", format_rupees(acct["balance"])),
            ("Account Status", acct["status"]),
            ("Opened On", acct["created_at"]),
        ]:
            self._kv_row(account_card.body, label, value)

        btns = tk.Frame(account_card.body, bg=WHITE)
        btns.pack(fill="x", pady=(14, 0))
        make_button(
            btns,
            "Copy Account Number",
            lambda: self._copy_text(acct["account_number"]),
            variant="secondary",
        ).pack(side="left")

        # Edit Contact Information card
        edit_card = RoundedCard(root, padding=20, radius=12)
        edit_card.pack(fill="x", pady=(16, 0))
        tk.Label(
            edit_card.body, text="Update Contact Information", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 6))
        tk.Label(
            edit_card.body,
            text="Keep your email and phone number current. Student ID and course are managed by your college.",
            bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        err_lbl = tk.Label(
            edit_card.body, text="", bg=ERROR_SOFT, fg=ERROR,
            font=(FONT_FAMILY, 9, "bold"), anchor="w", padx=10, pady=6,
        )
        form_row = tk.Frame(edit_card.body, bg=WHITE)
        form_row.pack(fill="x")
        form_row.columnconfigure(0, weight=1)
        form_row.columnconfigure(1, weight=1)

        c0 = tk.Frame(form_row, bg=WHITE)
        c0.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        tk.Label(c0, text="Email Address", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x")
        email_e = ttk.Entry(c0)
        email_e.insert(0, acct["email"])
        email_e.pack(fill="x", pady=(3, 0))

        c1 = tk.Frame(form_row, bg=WHITE)
        c1.grid(row=0, column=1, sticky="ew", padx=(10, 0))
        tk.Label(c1, text="Phone Number (8–15 digits)", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x")
        phone_e = ttk.Entry(c1)
        phone_e.insert(0, acct["phone"])
        phone_e.pack(fill="x", pady=(3, 0))

        def save_contact():
            err_lbl.pack_forget()
            new_email = email_e.get().strip()
            new_phone = phone_e.get().strip()
            if not confirm_action(
                self,
                "Save Contact Changes",
                "Update your student contact details?",
                [("New Email", new_email), ("New Phone", new_phone)],
                confirm_text="Save Changes",
            ):
                return
            try:
                updated = update_student_profile(self.student_id, new_email, new_phone)
                self.student["email"] = updated["email"]
                self.student["phone"] = updated["phone"]
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                err_lbl.configure(text=str(exc))
                err_lbl.pack(fill="x", pady=(0, 8), before=form_row)
                return
            self.refresh_current()
            messagebox.showinfo("Profile Updated", "Contact information updated.", parent=self)

        make_button(edit_card.body, "Save Contact Info", save_contact, variant="primary").pack(
            anchor="w", pady=(14, 0)
        )

    def _copy_text(self, text: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(text)
        messagebox.showinfo("Copied", f"Copied {text} to clipboard.", parent=self)

    def _kv_row(self, parent: tk.Misc, label: str, value: str) -> None:
        row = tk.Frame(parent, bg=WHITE, pady=6)
        row.pack(fill="x")
        tk.Label(row, text=label, bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9)).pack(side="left")
        tk.Label(row, text=value, bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 10, "bold")).pack(side="right")
        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x")

    # ------------------------------------------------------------------ Banking
    def _build_banking(self, root: tk.Frame) -> None:
        acct = get_account(self.account_number)

        op_card = RoundedCard(root, padding=20, radius=12)
        op_card.pack(fill="x", pady=(0, 16))

        top = tk.Frame(op_card.body, bg=WHITE)
        top.pack(fill="x", pady=(0, 12))
        tk.Label(
            top,
            text=f"Current Balance: {format_rupees(acct['balance'])}",
            bg=WHITE, fg=NAVY, font=(FONT_FAMILY, 14, "bold"),
        ).pack(side="left")
        status_badge(top, acct["status"]).pack(side="right")

        mode_bar = tk.Frame(op_card.body, bg=WHITE)
        mode_bar.pack(fill="x", pady=(0, 12))
        for key, label in [("deposit", "Deposit"), ("withdraw", "Withdraw"), ("transfer", "Transfer Money")]:
            active = self._banking_mode == key
            make_button(
                mode_bar,
                label,
                lambda k=key: self._switch_banking_mode(k),
                variant="primary" if active else "subtle",
                padx=14,
                pady=7,
                font_size=9,
            ).pack(side="left", padx=(0, 8))

        feedback = tk.Label(
            op_card.body, text="", font=(FONT_FAMILY, 9, "bold"), anchor="w", padx=10, pady=7
        )

        def set_feedback(msg: str = "", error: bool = True) -> None:
            if not msg:
                feedback.pack_forget()
                return
            feedback.configure(
                text=msg,
                bg=ERROR_SOFT if error else SUCCESS_SOFT,
                fg=ERROR if error else SUCCESS,
            )
            feedback.pack(fill="x", pady=(0, 10), before=form)

        form = tk.Frame(op_card.body, bg=WHITE)
        form.pack(fill="x")

        receiver_entry = None
        if self._banking_mode == "transfer":
            tk.Label(
                form, text="Receiver Account Number", bg=WHITE, fg=TEXT,
                font=(FONT_FAMILY, 9, "bold"), anchor="w",
            ).pack(fill="x", pady=(4, 2))
            receiver_entry = ttk.Entry(form, width=36)
            receiver_entry.pack(anchor="w", pady=(0, 8))

        tk.Label(
            form, text="Amount (whole ₹)", bg=WHITE, fg=TEXT,
            font=(FONT_FAMILY, 9, "bold"), anchor="w",
        ).pack(fill="x", pady=(4, 2))
        amt_entry = ttk.Entry(form, width=36)
        amt_entry.pack(anchor="w")

        def execute_op():
            set_feedback("")
            try:
                amount = parse_whole_amount(amt_entry.get(), "Amount")
                if self._banking_mode == "deposit":
                    if not confirm_action(
                        self,
                        "Confirm Deposit",
                        "Record a simulated cash deposit to your account?",
                        [("Account", self.account_number), ("Amount", format_rupees(amount))],
                        confirm_text="Deposit",
                    ):
                        return
                    new_bal = deposit(self.account_number, amount)
                    msg = f"Deposited {format_rupees(amount)}. New balance: {format_rupees(new_bal)}."
                elif self._banking_mode == "withdraw":
                    if not confirm_action(
                        self,
                        "Confirm Withdrawal",
                        "Confirm simulated withdrawal from your account?",
                        [("Account", self.account_number), ("Amount", format_rupees(amount))],
                        confirm_text="Withdraw",
                        danger=True,
                    ):
                        return
                    new_bal = withdraw(self.account_number, amount)
                    msg = f"Withdrew {format_rupees(amount)}. New balance: {format_rupees(new_bal)}."
                else:
                    receiver = receiver_entry.get().strip().upper()
                    if not receiver:
                        raise ValueError("Enter a receiver account number.")
                    if not confirm_action(
                        self,
                        "Confirm Transfer",
                        "Verify recipient account and transfer amount before sending.",
                        [
                            ("From", self.account_number),
                            ("To", receiver),
                            ("Amount", format_rupees(amount)),
                        ],
                        confirm_text="Send Money",
                    ):
                        return
                    sender_bal, _recv_bal = transfer(self.account_number, receiver, amount)
                    msg = (
                        f"Transferred {format_rupees(amount)} to {receiver}. "
                        f"New balance: {format_rupees(sender_bal)}."
                    )
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                set_feedback(str(exc), error=True)
                return

            self.refresh_current()
            messagebox.showinfo("Success", msg, parent=self)

        btn_label = {
            "deposit": "Deposit Funds",
            "withdraw": "Withdraw Funds",
            "transfer": "Transfer Funds",
        }[self._banking_mode]
        make_button(
            form,
            btn_label,
            execute_op,
            variant="danger" if self._banking_mode == "withdraw" else "primary",
        ).pack(anchor="w", pady=(14, 0))

        # Transaction History Table (NO transaction_id exposed to students)
        hist_card = RoundedCard(root, padding=20, radius=12)
        hist_card.pack(fill="x")
        tk.Label(
            hist_card.body, text="Transaction History", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        table = DataTable(
            hist_card.body,
            columns=[
                ("created_at", "Date / Time", 150),
                ("transaction_type", "Type", 130),
                ("amount", "Amount", 110),
                ("balance_after", "Balance After", 120),
                ("related_account", "Related Account", 130),
                ("note", "Note", 220),
            ],
            filter_options=TX_FILTER_OPTIONS,
            filter_label="Type:",
            height=10,
            empty_text="No matching transactions found.",
        )
        table.set_filter_key("transaction_type")
        table.pack(fill="both", expand=True)

        rows = transaction_history(self.account_number, limit=300)
        table.set_rows(rows)

        def view_receipt():
            selected = table.selected_row()
            if not selected:
                messagebox.showwarning("Select Transaction", "Select a transaction row first.", parent=self)
                return
            try:
                receipt = get_transaction_receipt(self.account_number, selected["transaction_id"])
                show_receipt_dialog(self, receipt)
            except ValueError as exc:
                messagebox.showerror("Receipt Error", str(exc), parent=self)

        def export_tx_csv():
            if not rows:
                messagebox.showinfo("No Data", "No transactions to export.", parent=self)
                return
            path = filedialog.asksaveasfilename(
                parent=self,
                title="Export Transactions CSV",
                defaultextension=".csv",
                initialfile=f"transactions_{self.account_number}.csv",
                filetypes=[("CSV files", "*.csv")],
            )
            if not path:
                return
            try:
                export_csv(
                    path,
                    ["Date/Time", "Type", "Amount (INR)", "Balance After (INR)", "Related Account", "Note"],
                    rows,
                    ["created_at", "transaction_type", "amount", "balance_after", "related_account", "note"],
                )
            except OSError as exc:
                messagebox.showerror("Export Failed", str(exc), parent=self)
                return
            messagebox.showinfo("Exported", f"Transactions saved to:\n{path}", parent=self)

        make_button(
            table.toolbar_extra, "View Receipt", view_receipt,
            variant="subtle", padx=10, pady=5, font_size=9,
        ).pack(side="left", padx=(0, 6))
        make_button(
            table.toolbar_extra, "Export CSV", export_tx_csv,
            variant="secondary", padx=10, pady=5, font_size=9,
        ).pack(side="left")

    def _switch_banking_mode(self, mode: str) -> None:
        self._banking_mode = mode
        self.refresh_current()

    # ------------------------------------------------------------------ Campus Services (Fees)
    def _build_services(self, root: tk.Frame) -> None:
        acct = get_account(self.account_number)
        fees = list_fees(self.student_id)
        reminders = fee_reminders(self.student_id)
        urgency_by_id = {
            f["payment_id"]: ("OVERDUE" if f["urgency"] == "OVERDUE" else ("DUE SOON" if f["urgency"] == "DUE_SOON" else "UPCOMING"))
            for f in (reminders["overdue"] + reminders["due_soon"] + reminders["upcoming"])
        }
        enriched_fees = []
        for f in fees:
            item = dict(f)
            item["reminder"] = "SETTLED" if f["status"] == "PAID" else urgency_by_id.get(f["payment_id"], "UPCOMING")
            enriched_fees.append(item)

        stats = tk.Frame(root, bg=BG)
        stats.pack(fill="x", pady=(0, 14))
        for i in range(3):
            stats.columnconfigure(i, weight=1, uniform="fee_kpi")
        StatCard(
            stats, "AVAILABLE BALANCE", format_rupees(acct["balance"]),
            subtitle="Ready for fee settlement", accent=INDIGO,
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        StatCard(
            stats, "PENDING FEES", format_rupees(reminders["total_pending_amount"]),
            subtitle=f"{reminders['total_pending_count']} unpaid item(s)",
            accent=WARNING if reminders["total_pending_count"] else SUCCESS,
        ).grid(row=0, column=1, sticky="nsew", padx=6)
        StatCard(
            stats, "OVERDUE / DUE SOON",
            f"{len(reminders['overdue'])} / {len(reminders['due_soon'])}",
            subtitle=f"Reminder window: {reminders['lead_days']} day(s)",
            accent=ERROR if reminders["overdue"] else (WARNING if reminders["due_soon"] else SUCCESS),
        ).grid(row=0, column=2, sticky="nsew", padx=(6, 0))

        if reminders["alerts"]:
            for alert_msg in reminders["alerts"]:
                urgent = "overdue" in alert_msg.lower()
                tk.Label(
                    root,
                    text=f"Fee Reminder: {alert_msg}",
                    bg=ERROR_SOFT if urgent else WARNING_SOFT,
                    fg=ERROR if urgent else WARNING,
                    font=(FONT_FAMILY, 9, "bold"),
                    anchor="w",
                    padx=14,
                    pady=8,
                ).pack(fill="x", pady=(0, 12))

        card = RoundedCard(root, padding=20, radius=12)
        card.pack(fill="x")
        tk.Label(
            card.body, text="Assigned College Fees", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        # No payment_id visible to students; stored internally in table row_map
        table = DataTable(
            card.body,
            columns=[
                ("payment_type", "Fee Description", 210),
                ("amount", "Amount", 110),
                ("status", "Status", 95),
                ("reminder", "Reminder", 105),
                ("due_date", "Due Date", 120),
                ("paid_at", "Paid On", 160),
            ],
            filter_options=["ALL", "PENDING", "PAID"],
            filter_label="Status:",
            height=10,
            empty_text="No college fees assigned to your account.",
        )
        table.set_filter_key("status")
        table.pack(fill="both", expand=True)
        table.set_rows(enriched_fees)

        def pay_selected():
            row = table.selected_row()
            if not row:
                messagebox.showwarning("Select Fee", "Select a fee record from the table first.", parent=self)
                return
            if row["status"] == "PAID":
                messagebox.showinfo("Already Paid", "This fee has already been paid.", parent=self)
                return
            if not confirm_action(
                self,
                "Confirm Fee Payment",
                "Pay this simulated college fee from your CampusBank account?",
                [
                    ("Fee", row["payment_type"]),
                    ("Amount", format_rupees(row["amount"])),
                    ("Current Balance", format_rupees(acct["balance"])),
                ],
                confirm_text="Pay Fee",
            ):
                return
            try:
                new_bal = pay_fee(self.account_number, int(row["payment_id"]))
                self.refresh_current()
                messagebox.showinfo(
                    "Fee Paid",
                    f"{row['payment_type']} marked PAID.\nNew balance: {format_rupees(new_bal)}",
                    parent=self,
                )
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                messagebox.showerror("Payment Failed", str(exc), parent=self)

        make_button(
            table.toolbar_extra, "Pay Selected Fee", pay_selected,
            variant="success", padx=12, pady=6, font_size=9,
        ).pack(side="left")

        tk.Label(
            card.body,
            text="College fees are simulated locally; no real institutional payment is processed.",
            bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 8), anchor="w",
        ).pack(fill="x", pady=(10, 0))

    # ------------------------------------------------------------------ Expenses
    def _build_expenses(self, root: tk.Frame) -> None:
        summary = expense_summary(self.student_id)
        expenses = list_expenses(self.student_id, limit=300)

        top = tk.Frame(root, bg=BG)
        top.pack(fill="x", pady=(0, 16))
        top.columnconfigure(0, weight=1, uniform="exp_top")
        top.columnconfigure(1, weight=1, uniform="exp_top")

        add_card = RoundedCard(top, padding=20, radius=12)
        add_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(
            add_card.body, text="Record Expense", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 8))

        err_lbl = tk.Label(
            add_card.body, text="", bg=ERROR_SOFT, fg=ERROR,
            font=(FONT_FAMILY, 9, "bold"), anchor="w", padx=10, pady=6,
        )

        cat_lbl = tk.Label(add_card.body, text="Category", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w")
        cat_lbl.pack(fill="x")
        cat_combo = ttk.Combobox(add_card.body, values=EXPENSE_CATEGORIES, width=30)
        cat_combo.set("Food")
        cat_combo.pack(fill="x", pady=(3, 8))

        tk.Label(add_card.body, text="Amount (whole ₹)", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x")
        amt_entry = ttk.Entry(add_card.body)
        amt_entry.pack(fill="x", pady=(3, 8))

        tk.Label(add_card.body, text="Description (optional)", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x")
        desc_entry = ttk.Entry(add_card.body)
        desc_entry.pack(fill="x", pady=(3, 10))

        def save_exp():
            err_lbl.pack_forget()
            try:
                amount = parse_whole_amount(amt_entry.get(), "Expense amount")
                add_expense(self.student_id, cat_combo.get(), amount, desc_entry.get())
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                err_lbl.configure(text=str(exc))
                err_lbl.pack(fill="x", pady=(0, 8), before=cat_lbl)
                return
            self.refresh_current()
            messagebox.showinfo(
                "Expense Saved",
                "Expense entry saved. Expense logs are for tracking and do not deduct your bank balance.",
                parent=self,
            )

        make_button(add_card.body, "Save Expense", save_exp, variant="primary").pack(anchor="w")

        sum_card = RoundedCard(top, padding=20, radius=12)
        sum_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        tk.Label(
            sum_card.body,
            text=f"Monthly Summary ({summary['month']})",
            bg=WHITE, fg=NAVY, font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            sum_card.body,
            text=format_rupees(summary["total"]),
            bg=WHITE, fg=INDIGO, font=(FONT_FAMILY, 22, "bold"), anchor="w",
        ).pack(fill="x", pady=(4, 10))
        self._render_category_bars(sum_card.body, summary)

        # Monthly Budget Planner card
        budgets = budget_status(self.student_id, summary["month"])
        budget_card = RoundedCard(root, padding=20, radius=12)
        budget_card.pack(fill="x", pady=(0, 16))
        bhdr = tk.Frame(budget_card.body, bg=WHITE)
        bhdr.pack(fill="x", pady=(0, 8))
        tk.Label(
            bhdr,
            text=f"Monthly Budget Planner ({budgets['month']})",
            bg=WHITE, fg=NAVY, font=(FONT_FAMILY, 13, "bold"),
        ).pack(side="left")
        tk.Label(
            bhdr,
            text=f"Warning alert at {budgets['warning_pct']}%",
            bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9),
        ).pack(side="right")

        for warn_msg in budgets["warnings"]:
            urgent = "exceeded" in warn_msg.lower()
            tk.Label(
                budget_card.body,
                text=warn_msg,
                bg=ERROR_SOFT if urgent else WARNING_SOFT,
                fg=ERROR if urgent else WARNING,
                font=(FONT_FAMILY, 9, "bold"),
                anchor="w",
                padx=10,
                pady=6,
            ).pack(fill="x", pady=(0, 8))

        b_form = tk.Frame(budget_card.body, bg=WHITE)
        b_form.pack(fill="x", pady=(0, 12))
        tk.Label(b_form, text="Scope / Category:", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold")).pack(side="left", padx=(0, 6))
        b_cat = ttk.Combobox(b_form, values=["OVERALL"] + EXPENSE_CATEGORIES, width=20)
        b_cat.set("OVERALL")
        b_cat.pack(side="left", padx=(0, 12))
        tk.Label(b_form, text="Monthly Limit (₹):", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold")).pack(side="left", padx=(0, 6))
        b_amt = ttk.Entry(b_form, width=16)
        b_amt.pack(side="left", padx=(0, 10))

        def save_budget_limit():
            try:
                limit_val = parse_whole_amount(b_amt.get(), "Budget limit")
                set_budget(self.student_id, b_cat.get(), limit_val, budgets["month"])
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                messagebox.showerror("Budget Error", str(exc), parent=self)
                return
            self.refresh_current()

        make_button(b_form, "Set Budget", save_budget_limit, variant="primary", padx=12, pady=5, font_size=9).pack(side="left")

        budget_items = ([budgets["overall"]] if budgets["overall"] else []) + budgets["categories"]
        if not budget_items:
            tk.Label(
                budget_card.body,
                text="No monthly limits set yet. Choose OVERALL or a category above to start tracking.",
                bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9), anchor="w",
            ).pack(fill="x")
        else:
            for item in budget_items:
                brow = tk.Frame(budget_card.body, bg=BG, padx=12, pady=8)
                brow.pack(fill="x", pady=3)
                top_b = tk.Frame(brow, bg=BG)
                top_b.pack(fill="x")
                title_lbl = "Overall Monthly Budget" if item["category"] == "OVERALL" else f"{item['category']} Budget"
                tk.Label(top_b, text=title_lbl, bg=BG, fg=NAVY, font=(FONT_FAMILY, 9, "bold")).pack(side="left")
                status_badge(top_b, item["status"], status="OVERDUE" if item["status"] == "EXCEEDED" else ("PENDING" if item["status"] == "WARNING" else "ACTIVE")).pack(side="left", padx=8)
                def remove_budget(cat: str = item["category"]) -> None:
                    try:
                        delete_budget(self.student_id, cat, budgets["month"])
                    except (ValueError, RuntimeError, sqlite3.Error) as exc:
                        messagebox.showerror("Budget Error", str(exc), parent=self)
                        return
                    self.refresh_current()

                make_button(
                    top_b, "Remove", remove_budget,
                    variant="secondary", padx=8, pady=2, font_size=8,
                ).pack(side="right")
                tk.Label(
                    top_b,
                    text=f"{format_rupees(item['spent'])} / {format_rupees(item['limit'])} ({item['pct']}%)",
                    bg=BG, fg=TEXT, font=(FONT_FAMILY, 9, "bold"),
                ).pack(side="right", padx=(0, 8))
                track = tk.Frame(brow, bg="#E2E8F0", height=8)
                track.pack(fill="x", pady=(5, 0))
                track.pack_propagate(False)
                bar_col = ERROR if item["status"] == "EXCEEDED" else (WARNING if item["status"] == "WARNING" else SUCCESS)
                fill = tk.Frame(track, bg=bar_col, height=8)
                fill.place(relx=0, rely=0, relwidth=min(1.0, max(0.03, item["spent"] / item["limit"])), relheight=1.0)

        # Expense History (NO expense_id shown to students)
        hist = RoundedCard(root, padding=20, radius=12)
        hist.pack(fill="x")
        tk.Label(
            hist.body, text="Expense History", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        table = DataTable(
            hist.body,
            columns=[
                ("created_at", "Date / Time", 160),
                ("category", "Category", 150),
                ("amount", "Amount", 120),
                ("description", "Description", 360),
            ],
            height=9,
            empty_text="No personal expenses recorded yet.",
        )
        table.pack(fill="both", expand=True)
        table.set_rows(expenses)

        def export_exp_csv():
            if not expenses:
                messagebox.showinfo("No Data", "No expenses to export.", parent=self)
                return
            path = filedialog.asksaveasfilename(
                parent=self,
                title="Export Expenses CSV",
                defaultextension=".csv",
                initialfile=f"expenses_{self.student_id}.csv",
                filetypes=[("CSV files", "*.csv")],
            )
            if not path:
                return
            try:
                export_csv(
                    path,
                    ["Date/Time", "Category", "Amount (INR)", "Description"],
                    expenses,
                    ["created_at", "category", "amount", "description"],
                )
            except OSError as exc:
                messagebox.showerror("Export Failed", str(exc), parent=self)
                return
            messagebox.showinfo("Exported", f"Expenses saved to:\n{path}", parent=self)

        make_button(
            table.toolbar_extra, "Export CSV", export_exp_csv,
            variant="secondary", padx=10, pady=5, font_size=9,
        ).pack(side="left")

    # ------------------------------------------------------------------ Statements
    def _build_statements(self, root: tk.Frame) -> None:
        default_month = getattr(self, "_statement_month", datetime.now().strftime("%Y-%m"))
        ctrl = RoundedCard(root, padding=16, radius=12)
        ctrl.pack(fill="x", pady=(0, 16))
        row = tk.Frame(ctrl.body, bg=WHITE)
        row.pack(fill="x")
        tk.Label(
            row, text="Statement Month (YYYY-MM):", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 10, "bold")
        ).pack(side="left", padx=(0, 8))
        month_entry = ttk.Entry(row, width=14)
        month_entry.insert(0, default_month)
        month_entry.pack(side="left", padx=(0, 8))

        try:
            stmt = student_statement(self.account_number, default_month)
        except ValueError:
            stmt = student_statement(self.account_number, datetime.now().strftime("%Y-%m"))

        def reload_month():
            try:
                student_statement(self.account_number, month_entry.get())
            except ValueError as exc:
                messagebox.showerror("Invalid Month", str(exc), parent=self)
                return
            self._statement_month = month_entry.get().strip()
            self.refresh_current()

        def export_stmt_csv():
            path = filedialog.asksaveasfilename(
                parent=self,
                title="Export Monthly Statement CSV",
                defaultextension=".csv",
                initialfile=f"statement_{self.account_number}_{stmt['month']}.csv",
                filetypes=[("CSV files", "*.csv")],
            )
            if not path:
                return
            try:
                export_csv(
                    path,
                    ["Date/Time", "Type", "Amount (INR)", "Balance After (INR)", "Related Account", "Note"],
                    stmt["transactions"],
                    ["created_at", "transaction_type", "amount", "balance_after", "related_account", "note"],
                )
            except OSError as exc:
                messagebox.showerror("Export Failed", str(exc), parent=self)
                return
            messagebox.showinfo("Exported", f"Monthly statement saved to:\n{path}", parent=self)

        def export_stmt_pdf():
            path = filedialog.asksaveasfilename(
                parent=self,
                title="Export Monthly Statement PDF",
                defaultextension=".pdf",
                initialfile=f"statement_{self.account_number}_{stmt['month']}.pdf",
                filetypes=[("PDF files", "*.pdf")],
            )
            if not path:
                return
            try:
                saved = export_statement_pdf(self.account_number, stmt["month"], path)
                messagebox.showinfo("Exported", f"Printable PDF statement saved to:\n{saved}", parent=self)
            except Exception as exc:
                messagebox.showerror("Export Failed", str(exc), parent=self)

        make_button(row, "Load Statement", reload_month, variant="primary", padx=12, pady=6, font_size=9).pack(side="left")
        make_button(row, "Export PDF", export_stmt_pdf, variant="subtle", padx=12, pady=6, font_size=9).pack(side="right", padx=(8, 0))
        make_button(row, "Export CSV", export_stmt_csv, variant="secondary", padx=12, pady=6, font_size=9).pack(side="right")

        kpi = tk.Frame(root, bg=BG)
        kpi.pack(fill="x", pady=(0, 16))
        for i in range(4):
            kpi.columnconfigure(i, weight=1, uniform="stmt_kpi")

        StatCard(kpi, "OPENING BALANCE", format_rupees(stmt["opening_balance"]), accent=MUTED).grid(
            row=0, column=0, sticky="nsew", padx=(0, 6)
        )
        StatCard(kpi, "TOTAL DEPOSITS", format_rupees(stmt["total_deposits"]), accent=SUCCESS).grid(
            row=0, column=1, sticky="nsew", padx=6
        )
        StatCard(kpi, "TOTAL WITHDRAWALS", format_rupees(stmt["total_withdrawals"]), accent=ERROR).grid(
            row=0, column=2, sticky="nsew", padx=6
        )
        StatCard(kpi, "CLOSING BALANCE", format_rupees(stmt["closing_balance"]), accent=INDIGO).grid(
            row=0, column=3, sticky="nsew", padx=(6, 0)
        )

        tx_card = RoundedCard(root, padding=20, radius=12)
        tx_card.pack(fill="x")
        tk.Label(
            tx_card.body,
            text=f"Statement Entries — {stmt['month']}",
            bg=WHITE, fg=NAVY, font=(FONT_FAMILY, 12, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))
        table = DataTable(
            tx_card.body,
            columns=[
                ("created_at", "Date / Time", 155),
                ("transaction_type", "Type", 130),
                ("amount", "Amount", 110),
                ("balance_after", "Balance After", 120),
                ("related_account", "Counterparty", 125),
                ("note", "Note", 220),
            ],
            show_search=False,
            height=9,
            empty_text=f"No transactions recorded during {stmt['month']}.",
        )
        table.pack(fill="both", expand=True)
        table.set_rows(stmt["transactions"])

    # ------------------------------------------------------------------ Settings
    def _build_settings(self, root: tk.Frame) -> None:
        grid = tk.Frame(root, bg=BG)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="set_col")
        grid.columnconfigure(1, weight=1, uniform="set_col")

        pin_card = RoundedCard(grid, padding=20, radius=12)
        pin_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(
            pin_card.body, text="Change Account PIN", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        err = tk.Label(
            pin_card.body, text="", bg=ERROR_SOFT, fg=ERROR,
            font=(FONT_FAMILY, 9, "bold"), anchor="w", padx=10, pady=6,
        )

        pin_first_lbl = tk.Label(pin_card.body, text="Current PIN", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w")
        pin_first_lbl.pack(fill="x")
        old_e = ttk.Entry(pin_card.body, show="*")
        old_e.pack(fill="x", pady=(3, 8))

        tk.Label(pin_card.body, text="New PIN (4–8 digits)", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x")
        new_e = ttk.Entry(pin_card.body, show="*")
        new_e.pack(fill="x", pady=(3, 8))

        tk.Label(pin_card.body, text="Confirm New PIN", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x")
        conf_e = ttk.Entry(pin_card.body, show="*")
        conf_e.pack(fill="x", pady=(3, 12))

        def update_pin():
            err.pack_forget()
            if new_e.get().strip() != conf_e.get().strip():
                err.configure(text="New PIN and confirmation do not match.")
                err.pack(fill="x", pady=(0, 8), before=pin_first_lbl)
                return
            if not confirm_action(
                self, "Confirm PIN Change", "Update the login PIN for your CampusBank account?"
            ):
                return
            try:
                change_pin(self.account_number, old_e.get().strip(), new_e.get().strip())
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                err.configure(text=str(exc))
                err.pack(fill="x", pady=(0, 8), before=pin_first_lbl)
                return
            old_e.delete(0, "end")
            new_e.delete(0, "end")
            conf_e.delete(0, "end")
            messagebox.showinfo("PIN Updated", "Your account PIN has been changed.", parent=self)

        make_button(pin_card.body, "Update PIN", update_pin, variant="primary").pack(anchor="w")

        info_card = RoundedCard(grid, padding=20, radius=12)
        info_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        tk.Label(
            info_card.body, text="Alert & Budget Preferences", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 13, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        prefs = get_student_preferences(self.student_id)
        pref_err = tk.Label(
            info_card.body, text="", bg=ERROR_SOFT, fg=ERROR,
            font=(FONT_FAMILY, 9, "bold"), anchor="w", padx=10, pady=6,
        )

        pref_first_lbl = tk.Label(info_card.body, text="Budget Warning Threshold (50–95%)", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w")
        pref_first_lbl.pack(fill="x")
        warn_e = ttk.Entry(info_card.body)
        warn_e.insert(0, str(prefs["budget_warning_pct"]))
        warn_e.pack(fill="x", pady=(3, 8))

        tk.Label(info_card.body, text="Fee Reminder Lead Window (1–30 days)", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x")
        days_e = ttk.Entry(info_card.body)
        days_e.insert(0, str(prefs["fee_reminder_days"]))
        days_e.pack(fill="x", pady=(3, 8))

        tk.Label(info_card.body, text="Low Balance Alert Threshold (₹)", bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x")
        low_e = ttk.Entry(info_card.body)
        low_e.insert(0, str(prefs["low_balance_alert"]))
        low_e.pack(fill="x", pady=(3, 12))

        def save_prefs():
            pref_err.pack_forget()
            try:
                pct = parse_whole_amount(warn_e.get(), "Budget warning %")
                days = parse_whole_amount(days_e.get(), "Fee reminder days")
                low_amt = parse_whole_amount(low_e.get(), "Low balance alert", allow_zero=True)
                update_student_preferences(self.student_id, pct, days, low_amt)
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                pref_err.configure(text=str(exc))
                pref_err.pack(fill="x", pady=(0, 8), before=pref_first_lbl)
                return
            messagebox.showinfo("Preferences Saved", "Account alert preferences updated.", parent=self)

        p_btns = tk.Frame(info_card.body, bg=WHITE)
        p_btns.pack(fill="x", pady=(2, 12))
        make_button(p_btns, "Save Preferences", save_prefs, variant="primary").pack(side="left")
        make_button(p_btns, "Sign Out", self._confirm_logout, variant="danger").pack(side="right")

        tk.Label(
            info_card.body,
            text="PINs are stored with salted PBKDF2-HMAC-SHA256 hashing. Educational simulator only.",
            bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 8), anchor="w",
        ).pack(fill="x")
