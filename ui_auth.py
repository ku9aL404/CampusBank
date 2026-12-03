"""Modern authentication and registration portal for CampusBank."""
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from banking import (
    admin_exists,
    authenticate_admin,
    authenticate_student,
    create_admin,
    get_pin_recovery_question,
    parse_whole_amount,
    register_student,
    reset_forgotten_pin,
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
    NAVY_SURFACE,
    RoundedCard,
    ScrollablePage,
    SIDEBAR_MUTED,
    SUCCESS,
    SUCCESS_SOFT,
    TEXT,
    WHITE,
    make_button,
)


class AuthPortal(tk.Frame):
    """Split-screen fintech landing, login, and registration screen."""

    def __init__(self, parent: tk.Misc, on_student_login, on_admin_login):
        super().__init__(parent, bg=BG)
        self.on_student_login = on_student_login
        self.on_admin_login = on_admin_login
        self._active_tab = "student_login"

        # Left brand panel
        hero = tk.Frame(self, bg=NAVY, width=360, padx=36, pady=42)
        hero.pack(side="left", fill="y")
        hero.pack_propagate(False)

        tk.Label(
            hero,
            text="CAMPUSBANK",
            bg=NAVY,
            fg=INDIGO,
            font=(FONT_FAMILY, 10, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            hero,
            text="Student Banking &\nCollege Finance",
            bg=NAVY,
            fg=WHITE,
            font=(FONT_FAMILY, 24, "bold"),
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(10, 12))
        tk.Label(
            hero,
            text=(
                "Manage simulated student accounts, peer transfers, daily expenses, "
                "monthly statements, and college fee records in one clean workspace."
            ),
            bg=NAVY,
            fg=SIDEBAR_MUTED,
            font=(FONT_FAMILY, 10),
            wraplength=285,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(0, 28))

        highlights = [
            ("Protected Access", "Salted PBKDF2-HMAC-SHA256 PIN and password hashing."),
            ("Atomic Operations", "SQLite transaction guards prevent partial transfers."),
            ("Clear Insights", "Category spending summaries, statements, and CSV exports."),
        ]
        for title, desc in highlights:
            box = tk.Frame(hero, bg=NAVY_SURFACE, padx=14, pady=12)
            box.pack(fill="x", pady=6)
            tk.Label(
                box, text=title, bg=NAVY_SURFACE, fg=WHITE,
                font=(FONT_FAMILY, 10, "bold"), anchor="w",
            ).pack(fill="x")
            tk.Label(
                box, text=desc, bg=NAVY_SURFACE, fg=SIDEBAR_MUTED,
                font=(FONT_FAMILY, 8), wraplength=260, justify="left", anchor="w",
            ).pack(fill="x", pady=(2, 0))

        tk.Label(
            hero,
            text="Educational banking simulator only.\nDo not enter real banking PINs or financial data.",
            bg=NAVY,
            fg=SIDEBAR_MUTED,
            font=(FONT_FAMILY, 8),
            justify="left",
            anchor="w",
        ).pack(side="bottom", fill="x")

        # Right form area
        right = ScrollablePage(self, bg=BG)
        right.pack(side="left", fill="both", expand=True)

        wrap = tk.Frame(right.inner, bg=BG, padx=36, pady=34)
        wrap.pack(fill="both", expand=True)

        self.card = RoundedCard(wrap, padding=26, radius=14)
        self.card.pack(fill="x", expand=False, pady=(10, 10))

        self.tab_bar = tk.Frame(self.card.body, bg=WHITE)
        self.tab_bar.pack(fill="x", pady=(0, 16))

        self.banner = tk.Label(
            self.card.body,
            text="",
            font=(FONT_FAMILY, 9, "bold"),
            wraplength=460,
            justify="left",
            anchor="w",
            padx=12,
            pady=8,
        )

        self.form_host = tk.Frame(self.card.body, bg=WHITE)
        self.form_host.pack(fill="x")

        self.prefill_account = ""
        self._render_tabs()
        self.show_tab("student_login")

    def _render_tabs(self) -> None:
        for child in self.tab_bar.winfo_children():
            child.destroy()
        tabs = [
            ("student_login", "Student Login"),
            ("register", "Register Student"),
            ("admin_login", "Admin Login"),
        ]
        if not admin_exists():
            tabs.append(("admin_setup", "First Admin"))

        for key, label in tabs:
            active = key == self._active_tab
            btn = tk.Button(
                self.tab_bar,
                text=label,
                command=lambda k=key: self.show_tab(k),
                bg=INDIGO if active else INDIGO_SOFT,
                fg=WHITE if active else INDIGO,
                activebackground=INDIGO,
                activeforeground=WHITE,
                relief="flat",
                bd=0,
                cursor="hand2",
                padx=12,
                pady=7,
                font=(FONT_FAMILY, 9, "bold"),
            )
            btn.pack(side="left", padx=(0, 6))

    def _set_banner(self, message: str = "", is_error: bool = True) -> None:
        if not message:
            self.banner.pack_forget()
            return
        self.banner.configure(
            text=message,
            bg=ERROR_SOFT if is_error else SUCCESS_SOFT,
            fg=ERROR if is_error else SUCCESS,
        )
        self.banner.pack(fill="x", pady=(0, 14), before=self.form_host)

    def show_tab(self, key: str) -> None:
        self._active_tab = key
        self._render_tabs()
        self._set_banner("")
        for child in self.form_host.winfo_children():
            child.destroy()

        if key == "student_login":
            self._build_student_login()
        elif key == "register":
            self._build_register()
        elif key == "admin_login":
            self._build_admin_login()
        elif key == "admin_setup":
            self._build_admin_setup()

    def _add_field(
        self,
        parent: tk.Misc,
        label: str,
        secret: bool = False,
        default: str = "",
    ) -> ttk.Entry:
        tk.Label(
            parent, text=label, bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w"
        ).pack(fill="x", pady=(8, 3))
        entry = ttk.Entry(parent, show="*" if secret else "")
        entry.pack(fill="x", ipady=2)
        if default:
            entry.insert(0, default)
        return entry

    def _build_student_login(self) -> None:
        tk.Label(
            self.form_host, text="Welcome back", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 16, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            self.form_host,
            text="Sign in with your CampusBank account number and 4–8 digit PIN.",
            bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9), anchor="w",
        ).pack(fill="x", pady=(2, 10))

        acct_entry = self._add_field(
            self.form_host, "Account Number (e.g. CB1234ABCD)", default=self.prefill_account
        )
        pin_entry = self._add_field(self.form_host, "PIN", secret=True)

        def submit(_event=None):
            acct = acct_entry.get().strip()
            pin = pin_entry.get().strip()
            if not acct or not pin:
                self._set_banner("Enter both your account number and PIN.")
                return
            try:
                student = authenticate_student(acct, pin)
                self.on_student_login(student)
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                self._set_banner(str(exc))

        pin_entry.bind("<Return>", submit)
        acct_entry.bind("<Return>", submit)
        make_button(
            self.form_host, "Sign In to Student Portal", submit, variant="primary", pady=10
        ).pack(fill="x", pady=(18, 4))
        make_button(
            self.form_host,
            "Forgot PIN?",
            lambda: self._open_forgot_pin(acct_entry.get().strip()),
            variant="subtle",
            pady=7,
        ).pack(fill="x", pady=(4, 0))

    def _open_forgot_pin(self, account_number: str) -> None:
        if not account_number:
            self._set_banner("Enter your account number before using Forgot PIN.")
            return

        try:
            question = get_pin_recovery_question(account_number)
        except (ValueError, sqlite3.Error) as exc:
            self._set_banner(str(exc))
            return

        win = tk.Toplevel(self)
        win.title("Forgot PIN")
        win.configure(bg=BG)
        win.transient(self)
        win.grab_set()
        card = tk.Frame(win, bg=WHITE, padx=24, pady=20)
        card.pack(fill="both", expand=True, padx=20, pady=20)

        tk.Label(card, text="Reset Forgotten PIN", bg=WHITE, fg=NAVY,
                 font=(FONT_FAMILY, 13, "bold")).pack(fill="x")
        tk.Label(card, text=question, bg=WHITE, fg=TEXT,
                 font=(FONT_FAMILY, 10), wraplength=360, anchor="w",
                 justify="left").pack(fill="x", pady=(14, 4))
        answer_entry = ttk.Entry(card)
        answer_entry.pack(fill="x", pady=(0, 10))

        tk.Label(card, text="New PIN (4–8 digits)", bg=WHITE, fg=TEXT,
                 font=(FONT_FAMILY, 9, "bold")).pack(fill="x")
        pin_entry = ttk.Entry(card, show="*")
        pin_entry.pack(fill="x", pady=(3, 12))

        feedback = tk.Label(card, text="", bg=ERROR_SOFT, fg=ERROR,
                            font=(FONT_FAMILY, 9, "bold"), anchor="w",
                            padx=10, pady=6)

        def submit():
            try:
                reset_forgotten_pin(account_number, answer_entry.get(), pin_entry.get())
            except (ValueError, sqlite3.Error) as exc:
                feedback.configure(text=str(exc), bg=ERROR_SOFT, fg=ERROR)
                feedback.pack(fill="x", pady=(0, 10))
                return
            feedback.configure(text="PIN reset successfully. You can sign in now.",
                               bg=SUCCESS_SOFT, fg=SUCCESS)
            feedback.pack(fill="x", pady=(0, 10))
            win.after(800, win.destroy)

        make_button(card, "Reset PIN", submit, variant="primary").pack(fill="x")

    def _build_register(self) -> None:
        tk.Label(
            self.form_host, text="Open a Student Account", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 16, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            self.form_host,
            text="Complete all fields to generate your CampusBank account number.",
            bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9), anchor="w",
        ).pack(fill="x", pady=(2, 8))

        grid = tk.Frame(self.form_host, bg=WHITE)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        def grid_field(row: int, col: int, label: str, secret: bool = False, default: str = ""):
            box = tk.Frame(grid, bg=WHITE)
            box.grid(row=row, column=col, sticky="ew", padx=(0 if col == 0 else 8, 8 if col == 0 else 0), pady=4)
            tk.Label(box, text=label, bg=WHITE, fg=TEXT, font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x")
            entry = ttk.Entry(box, show="*" if secret else "")
            entry.pack(fill="x", pady=(3, 0))
            if default:
                entry.insert(0, default)
            return entry

        f_id = grid_field(0, 0, "Student ID (e.g. S26CSE0046)")
        f_name = grid_field(0, 1, "Full Name")
        f_course = grid_field(1, 0, "Course (e.g. B.Tech CSE)")
        f_year = grid_field(1, 1, "Academic Year (1–8)")
        f_email = grid_field(2, 0, "Email Address")
        f_phone = grid_field(2, 1, "Phone Number (8–15 digits)")
        f_pin = grid_field(3, 0, "Choose 4–8 Digit PIN", secret=True)
        f_dep = grid_field(3, 1, "Opening Deposit (₹, 0 allowed)", default="0")
        f_question = grid_field(4, 0, "PIN Recovery Question")
        f_answer = grid_field(4, 1, "Answer (used to reset PIN)", secret=True)

        def submit():
            try:
                year_val = parse_whole_amount(f_year.get(), "Academic year")
                dep_val = parse_whole_amount(f_dep.get().strip() or "0", "Opening deposit", allow_zero=True)
                acct = register_student(
                    f_id.get(),
                    f_name.get(),
                    f_course.get(),
                    year_val,
                    f_email.get(),
                    f_phone.get(),
                    f_pin.get().strip(),
                    dep_val,
                    security_question=f_question.get(),
                    security_answer=f_answer.get(),
                )
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                self._set_banner(str(exc))
                return

            self.prefill_account = acct
            self._show_created_account_dialog(acct)
            self.show_tab("student_login")
            self._set_banner(
                f"Account {acct} created! Enter your PIN below to sign in.", is_error=False
            )

        make_button(
            self.form_host, "Create Student Account", submit, variant="primary", pady=10
        ).pack(fill="x", pady=(16, 4))

    def _show_created_account_dialog(self, account_number: str) -> None:
        win = tk.Toplevel(self)
        win.title("Account Created")
        win.configure(bg=BG)
        win.resizable(False, False)

        card = tk.Frame(win, bg=WHITE, highlightbackground=BORDER, highlightthickness=1, padx=24, pady=20)
        card.pack(fill="both", expand=True, padx=16, pady=16)

        tk.Label(
            card, text="Registration Successful", bg=WHITE, fg=SUCCESS, font=(FONT_FAMILY, 14, "bold")
        ).pack(anchor="w")
        tk.Label(
            card,
            text="Save your generated account number. You will use it to log in.",
            bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9),
        ).pack(anchor="w", pady=(4, 12))

        acct_box = tk.Frame(card, bg=INDIGO_SOFT, padx=16, pady=12)
        acct_box.pack(fill="x", pady=(0, 14))
        tk.Label(
            acct_box, text="YOUR ACCOUNT NUMBER", bg=INDIGO_SOFT, fg=INDIGO, font=(FONT_FAMILY, 8, "bold")
        ).pack(anchor="w")
        tk.Label(
            acct_box, text=account_number, bg=INDIGO_SOFT, fg=NAVY, font=(FONT_FAMILY, 18, "bold")
        ).pack(anchor="w", pady=(2, 0))

        btns = tk.Frame(card, bg=WHITE)
        btns.pack(fill="x")

        def copy_acct():
            self.clipboard_clear()
            self.clipboard_append(account_number)
            messagebox.showinfo("Copied", f"Account number {account_number} copied.", parent=win)

        make_button(btns, "Copy Number", copy_acct, variant="secondary").pack(side="left")
        make_button(btns, "Continue to Login", win.destroy, variant="primary").pack(side="right")

        win.update_idletasks()
        root = self.winfo_toplevel()
        x = root.winfo_rootx() + max(20, (root.winfo_width() - win.winfo_width()) // 2)
        y = root.winfo_rooty() + max(20, (root.winfo_height() - win.winfo_height()) // 2)
        win.geometry(f"+{x}+{y}")
        win.transient(root)
        win.grab_set()
        win.wait_window()

    def _build_admin_login(self) -> None:
        tk.Label(
            self.form_host, text="Administrator Portal", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 16, "bold"), anchor="w",
        ).pack(fill="x")
        if not admin_exists():
            tk.Label(
                self.form_host,
                text="No administrator exists yet. Open the First Admin tab to create one.",
                bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9), wraplength=440, justify="left", anchor="w",
            ).pack(fill="x", pady=(6, 12))
            make_button(
                self.form_host,
                "Go to First Admin Setup",
                lambda: self.show_tab("admin_setup"),
                variant="primary",
            ).pack(anchor="w")
            return

        tk.Label(
            self.form_host,
            text="Sign in to manage student accounts, college fees, and financial records.",
            bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9), anchor="w",
        ).pack(fill="x", pady=(2, 10))
        u_entry = self._add_field(self.form_host, "Admin Username")
        p_entry = self._add_field(self.form_host, "Admin Password", secret=True)

        def submit(_event=None):
            username = u_entry.get().strip()
            password = p_entry.get()
            if not username or not password:
                self._set_banner("Enter both admin username and password.")
                return
            try:
                if not authenticate_admin(username, password):
                    self._set_banner("Incorrect admin username or password.")
                    return
                self.on_admin_login(username)
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                self._set_banner(str(exc))

        p_entry.bind("<Return>", submit)
        make_button(
            self.form_host, "Sign In as Admin", submit, variant="primary", pady=10
        ).pack(fill="x", pady=(18, 4))

    def _build_admin_setup(self) -> None:
        if admin_exists():
            self.show_tab("admin_login")
            return
        tk.Label(
            self.form_host, text="Create First Administrator", bg=WHITE, fg=NAVY,
            font=(FONT_FAMILY, 16, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            self.form_host,
            text="First-time setup: create the local administrator credentials.",
            bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9), anchor="w",
        ).pack(fill="x", pady=(2, 10))

        u_entry = self._add_field(self.form_host, "Admin Username (at least 3 characters)")
        p_entry = self._add_field(self.form_host, "Admin Password (at least 10 characters)", secret=True)
        c_entry = self._add_field(self.form_host, "Confirm Password", secret=True)

        def submit():
            if p_entry.get() != c_entry.get():
                self._set_banner("Passwords do not match.")
                return
            try:
                create_admin(u_entry.get(), p_entry.get())
            except (ValueError, RuntimeError, sqlite3.Error) as exc:
                self._set_banner(str(exc))
                return
            self.show_tab("admin_login")
            self._set_banner("Admin account created. You can now log in.", is_error=False)

        make_button(
            self.form_host, "Create Admin Account", submit, variant="primary", pady=10
        ).pack(fill="x", pady=(18, 4))
