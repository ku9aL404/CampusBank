"""Modern fintech theme, colors, and reusable Tkinter widgets for CampusBank."""
import tkinter as tk
from tkinter import ttk

# Core design palette
NAVY = "#10172A"
NAVY_SURFACE = "#1E293B"
NAVY_HOVER = "#293548"
INDIGO = "#BA3B20"
INDIGO_HOVER = "#94301A"
INDIGO_SOFT = "#F7E9E5"
WHITE = "#FFFFFF"
BG = "#F5F7FC"
SUCCESS = "#16A34A"
SUCCESS_HOVER = "#15803D"
SUCCESS_SOFT = "#DCFCE7"
ERROR = "#DC2626"
ERROR_HOVER = "#B91C1C"
ERROR_SOFT = "#FEE2E2"
WARNING = "#D97706"
WARNING_SOFT = "#FEF3C7"
TEXT = "#0F172A"
MUTED = "#64748B"
SIDEBAR_MUTED = "#94A3B8"
BORDER = "#E2E8F0"
ROW_ALT = "#F8FAFC"

FONT_FAMILY = "Segoe UI"


def format_rupees(amount: int) -> str:
    """Format an integer rupee amount with grouping separators."""
    return f"₹{int(amount):,}"


def configure_styles(root: tk.Misc) -> None:
    """Configure ttk styles to align with the CampusBank fintech palette."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=WHITE)
    style.configure("TLabel", background=BG, foreground=TEXT, font=(FONT_FAMILY, 10))
    style.configure(
        "TEntry",
        fieldbackground=WHITE,
        foreground=TEXT,
        bordercolor=BORDER,
        lightcolor=INDIGO,
        darkcolor=BORDER,
        padding=(8, 6),
        font=(FONT_FAMILY, 10),
    )
    style.configure(
        "TCombobox",
        fieldbackground=WHITE,
        background=WHITE,
        foreground=TEXT,
        bordercolor=BORDER,
        padding=(6, 5),
        font=(FONT_FAMILY, 10),
    )
    style.configure(
        "Treeview",
        background=WHITE,
        fieldbackground=WHITE,
        foreground=TEXT,
        borderwidth=0,
        rowheight=32,
        font=(FONT_FAMILY, 9),
    )
    style.configure(
        "Treeview.Heading",
        background="#F1F5F9",
        foreground=NAVY,
        borderwidth=0,
        relief="flat",
        padding=(8, 7),
        font=(FONT_FAMILY, 9, "bold"),
    )
    style.map(
        "Treeview",
        background=[("selected", INDIGO_SOFT)],
        foreground=[("selected", INDIGO)],
    )
    style.map("Treeview.Heading", background=[("active", "#E2E8F0")])


def _draw_rounded_rect(
    canvas: tk.Canvas, x1: int, y1: int, x2: int, y2: int, radius: int, **kwargs
) -> int:
    r = max(2, min(radius, (x2 - x1) // 2, (y2 - y1) // 2))
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=18, **kwargs)


class RoundedCard(tk.Frame):
    """A card container with a subtle border and rounded corners drawn on a Canvas."""

    def __init__(
        self,
        parent: tk.Misc,
        padding: int = 18,
        radius: int = 12,
        bg: str = WHITE,
        border: str = BORDER,
        outer_bg: str | None = None,
        expand_body: bool = False,
    ):
        parent_bg = outer_bg or _safe_bg(parent)
        super().__init__(parent, bg=parent_bg, bd=0, highlightthickness=0)
        self._pad = padding
        self._radius = radius
        self._card_bg = bg
        self._border = border
        self._expand_body = expand_body
        self._canvas = tk.Canvas(
            self, bg=parent_bg, bd=0, highlightthickness=0, relief="flat"
        )
        self._canvas.pack(fill="both", expand=True)
        self.body = tk.Frame(self._canvas, bg=bg, bd=0, highlightthickness=0)
        self._win_id = self._canvas.create_window(
            padding, padding, window=self.body, anchor="nw"
        )
        self._rect_id = None
        self._canvas.bind("<Configure>", self._on_canvas_configure)
        self.body.bind("<Configure>", self._on_body_configure)

    def _on_canvas_configure(self, event=None) -> None:
        self._redraw()

    def _on_body_configure(self, event=None) -> None:
        if not self._expand_body:
            req_h = self.body.winfo_reqheight() + (self._pad * 2)
            if req_h > 10 and abs(self._canvas.winfo_height() - req_h) > 1:
                self._canvas.configure(height=req_h)
        self._redraw()

    def _redraw(self) -> None:
        w = max(self._canvas.winfo_width(), self.body.winfo_reqwidth() + self._pad * 2, 40)
        h = max(self._canvas.winfo_height(), self.body.winfo_reqheight() + self._pad * 2, 40)
        inner_w = max(w - self._pad * 2, 10)
        inner_h = max(h - self._pad * 2, 10)
        self._canvas.itemconfigure(self._win_id, width=inner_w)
        if self._expand_body:
            self._canvas.itemconfigure(self._win_id, height=inner_h)
        if self._rect_id is not None:
            self._canvas.delete(self._rect_id)
        self._rect_id = _draw_rounded_rect(
            self._canvas,
            1,
            1,
            w - 2,
            h - 2,
            self._radius,
            fill=self._card_bg,
            outline=self._border,
            width=1,
        )
        self._canvas.tag_lower(self._rect_id)


def _safe_bg(widget: tk.Misc) -> str:
    try:
        return widget.cget("bg")
    except tk.TclError:
        return BG


def make_button(
    parent: tk.Misc,
    text: str,
    command,
    variant: str = "primary",
    padx: int = 16,
    pady: int = 8,
    font_size: int = 10,
    width: int | None = None,
) -> tk.Button:
    """Create a styled flat button with hover feedback."""
    palettes = {
        "primary": (INDIGO, WHITE, INDIGO_HOVER, INDIGO),
        "secondary": (WHITE, TEXT, "#F1F5F9", "#CBD5E1"),
        "success": (SUCCESS, WHITE, SUCCESS_HOVER, SUCCESS),
        "danger": (ERROR, WHITE, ERROR_HOVER, ERROR),
        "subtle": (INDIGO_SOFT, INDIGO, "#E0E7FF", INDIGO_SOFT),
    }
    bg, fg, hover_bg, border_color = palettes.get(variant, palettes["primary"])
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=hover_bg,
        activeforeground=fg,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=border_color,
        highlightcolor=INDIGO,
        cursor="hand2",
        padx=padx,
        pady=pady,
        font=(FONT_FAMILY, font_size, "bold" if variant != "secondary" else "normal"),
    )
    if width is not None:
        btn.configure(width=width)
    btn.bind("<Enter>", lambda _e: btn.configure(bg=hover_bg))
    btn.bind("<Leave>", lambda _e: btn.configure(bg=bg))
    return btn


def status_colors(status: str) -> tuple[str, str]:
    """Return (background, foreground) colors for a status or transaction tag."""
    key = str(status).strip().upper()
    if key in {"ACTIVE", "PAID", "DEPOSIT", "TRANSFER_IN", "OPENING_DEPOSIT"}:
        return SUCCESS_SOFT, SUCCESS
    if key in {"BLOCKED", "CLOSED", "OVERDUE", "WITHDRAWAL", "TRANSFER_OUT"}:
        return ERROR_SOFT, ERROR
    if key in {"PENDING", "COLLEGE_FEE"}:
        return WARNING_SOFT, WARNING
    return INDIGO_SOFT, INDIGO


def status_badge(parent: tk.Misc, text: str, status: str | None = None) -> tk.Label:
    """Return a colored pill-style status label."""
    bg, fg = status_colors(status or text)
    return tk.Label(
        parent,
        text=f"  {text}  ",
        bg=bg,
        fg=fg,
        font=(FONT_FAMILY, 8, "bold"),
        padx=4,
        pady=2,
    )


class StatCard(RoundedCard):
    """Metric card used on Student and Admin Overview screens."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        value: str,
        subtitle: str = "",
        accent: str = INDIGO,
    ):
        super().__init__(parent, padding=16, radius=12)
        bar = tk.Frame(self.body, bg=accent, height=3)
        bar.pack(fill="x", pady=(0, 10))
        tk.Label(
            self.body,
            text=title,
            bg=WHITE,
            fg=MUTED,
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(fill="x")
        self.value_label = tk.Label(
            self.body,
            text=value,
            bg=WHITE,
            fg=NAVY,
            font=(FONT_FAMILY, 20, "bold"),
            anchor="w",
        )
        self.value_label.pack(fill="x", pady=(4, 2))
        self.sub_label = tk.Label(
            self.body,
            text=subtitle,
            bg=WHITE,
            fg=MUTED,
            font=(FONT_FAMILY, 8),
            anchor="w",
        )
        if subtitle:
            self.sub_label.pack(fill="x")


class ScrollablePage(tk.Frame):
    """Vertically scrollable workspace container that resizes cleanly with the window."""

    def __init__(self, parent: tk.Misc, bg: str = BG):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, bd=0, highlightthickness=0)
        self.vscroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vscroll.set)
        self.vscroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._sync_scroll_region)
        self.canvas.bind("<Configure>", self._sync_width)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)
        self.bind("<Destroy>", self._on_destroy)

    def _sync_scroll_region(self, _event=None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _sync_width(self, event) -> None:
        self.canvas.itemconfigure(self._win_id, width=event.width)

    def _on_mousewheel(self, event) -> None:
        if self.canvas.winfo_exists():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _bind_wheel(self, _event=None) -> None:
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _unbind_wheel(self, _event=None) -> None:
        self.canvas.unbind_all("<MouseWheel>")

    def _on_destroy(self, event) -> None:
        if event.widget is self:
            try:
                self.unbind_all("<MouseWheel>")
            except tk.TclError:
                pass


class DataTable(tk.Frame):
    """Searchable, filterable, sortable Treeview table with status coloring."""

    def __init__(
        self,
        parent: tk.Misc,
        columns: list[tuple[str, str, int]],
        filter_options: list[str] | None = None,
        filter_label: str = "Filter:",
        show_search: bool = True,
        height: int = 11,
        on_select=None,
        empty_text: str = "No records found.",
    ):
        super().__init__(parent, bg=WHITE)
        self.columns = columns  # (key, heading, width)
        self._rows: list[dict] = []
        self._row_map: dict[str, dict] = {}
        self._sort_state: tuple[str, bool] | None = None
        self._on_select = on_select
        self._empty_text = empty_text
        self._filter_key: str | None = None

        if show_search or filter_options:
            toolbar = tk.Frame(self, bg=WHITE)
            toolbar.pack(fill="x", pady=(0, 10))
            if show_search:
                tk.Label(
                    toolbar, text="Search:", bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9, "bold")
                ).pack(side="left", padx=(0, 6))
                self.search_var = tk.StringVar()
                self.search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=28)
                self.search_entry.pack(side="left", padx=(0, 10))
                self.search_var.trace_add("write", lambda *_: self._apply_filters())
            else:
                self.search_var = tk.StringVar()

            if filter_options:
                tk.Label(
                    toolbar, text=filter_label, bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9, "bold")
                ).pack(side="left", padx=(0, 6))
                self.filter_var = tk.StringVar(value=filter_options[0])
                self.filter_combo = ttk.Combobox(
                    toolbar,
                    textvariable=self.filter_var,
                    values=filter_options,
                    state="readonly",
                    width=16,
                )
                self.filter_combo.pack(side="left", padx=(0, 10))
                self.filter_combo.bind("<<ComboboxSelected>>", lambda _e: self._apply_filters())
            else:
                self.filter_var = tk.StringVar(value="ALL")

            self.toolbar_extra = tk.Frame(toolbar, bg=WHITE)
            self.toolbar_extra.pack(side="right")
        else:
            self.search_var = tk.StringVar()
            self.filter_var = tk.StringVar(value="ALL")
            self.toolbar_extra = None

        table_wrap = tk.Frame(self, bg=WHITE)
        table_wrap.pack(fill="both", expand=True)

        keys = [c[0] for c in columns]
        self.tree = ttk.Treeview(
            table_wrap, columns=keys, show="headings", height=height, selectmode="browse"
        )
        for key, heading, width in columns:
            self.tree.heading(
                key, text=heading, command=lambda k=key: self.sort_by(k)
            )
            anchor = "e" if "amount" in key or "balance" in key else "w"
            self.tree.column(key, width=width, minwidth=60, anchor=anchor)

        self.tree.tag_configure("even", background=WHITE)
        self.tree.tag_configure("odd", background=ROW_ALT)
        self.tree.tag_configure("status_active", foreground=SUCCESS)
        self.tree.tag_configure("status_paid", foreground=SUCCESS)
        self.tree.tag_configure("status_blocked", foreground=ERROR)
        self.tree.tag_configure("status_closed", foreground=ERROR)
        self.tree.tag_configure("status_overdue", foreground=ERROR)
        self.tree.tag_configure("status_pending", foreground=WARNING)
        self.tree.tag_configure("status_due_soon", foreground=WARNING)

        yscroll = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        xscroll = ttk.Scrollbar(table_wrap, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        table_wrap.rowconfigure(0, weight=1)
        table_wrap.columnconfigure(0, weight=1)

        self.empty_label = tk.Label(
            table_wrap,
            text=empty_text,
            bg=WHITE,
            fg=MUTED,
            font=(FONT_FAMILY, 10),
        )
        self.tree.bind("<<TreeviewSelect>>", self._handle_select)

    def set_filter_key(self, key: str) -> None:
        """Specify which dict key the filter dropdown matches against."""
        self._filter_key = key

    def set_rows(self, rows: list[dict]) -> None:
        """Replace backing dataset and refresh visible rows."""
        self._rows = list(rows)
        self._apply_filters()

    def _format_cell(self, key: str, value) -> str:
        if value is None or value == "":
            return "-" if key == "related_account" else ""
        if key in {"amount", "balance", "balance_after", "total"} and isinstance(value, int):
            return format_rupees(value)
        return str(value)

    def _apply_filters(self) -> None:
        query = self.search_var.get().strip().lower()
        flt = self.filter_var.get().strip().upper()
        filtered = []
        for row in self._rows:
            if flt and flt != "ALL" and self._filter_key:
                if str(row.get(self._filter_key, "")).strip().upper() != flt:
                    continue
            if query:
                haystack = " ".join(
                    str(v) for k, v in row.items() if k in {c[0] for c in self.columns}
                ).lower()
                if query not in haystack:
                    continue
            filtered.append(row)

        if self._sort_state is not None:
            sort_key, reverse = self._sort_state
            filtered.sort(key=lambda r: _sort_value(r.get(sort_key)), reverse=reverse)

        self._render_rows(filtered)

    def _render_rows(self, rows: list[dict]) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._row_map.clear()

        if not rows:
            self.empty_label.place(relx=0.5, rely=0.48, anchor="center")
            return
        self.empty_label.place_forget()

        keys = [c[0] for c in self.columns]
        for idx, row in enumerate(rows):
            values = tuple(self._format_cell(k, row.get(k)) for k in keys)
            tags = ["even" if idx % 2 == 0 else "odd"]
            status_val = str(row.get("reminder") or row.get("status", "")).strip().lower().replace(" ", "_")
            if status_val in {"active", "paid", "blocked", "closed", "pending", "overdue", "due_soon"}:
                tags.append(f"status_{status_val}")
            iid = self.tree.insert("", "end", values=values, tags=tuple(tags))
            self._row_map[iid] = row

    def sort_by(self, key: str) -> None:
        """Sort rows ascending/descending by column key and update heading indicator."""
        reverse = False
        if self._sort_state and self._sort_state[0] == key:
            reverse = not self._sort_state[1]
        self._sort_state = (key, reverse)
        arrow = " ▼" if reverse else " ▲"
        for col_key, heading, _w in self.columns:
            label = f"{heading}{arrow}" if col_key == key else heading
            self.tree.heading(col_key, text=label)
        self._apply_filters()

    def selected_row(self) -> dict | None:
        """Return the backing dictionary for the currently selected row."""
        selection = self.tree.selection()
        if not selection:
            return None
        return self._row_map.get(selection[0])

    def _handle_select(self, _event=None) -> None:
        if self._on_select is not None:
            self._on_select(self.selected_row())


def _sort_value(value):
    if value is None:
        return (1, 0, "")
    if isinstance(value, (int, float)):
        return (0, float(value), "")
    text = str(value).strip()
    cleaned = text.replace("₹", "").replace(",", "")
    if cleaned.isdigit():
        return (0, float(cleaned), "")
    return (0, 0.0, text.lower())


def confirm_action(
    parent: tk.Misc,
    title: str,
    message: str,
    details: list[tuple[str, str]] | None = None,
    confirm_text: str = "Confirm",
    danger: bool = False,
) -> bool:
    """Display a styled modal confirmation dialog and return True if confirmed."""
    result = {"ok": False}
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(bg=BG)
    win.resizable(False, False)

    card = tk.Frame(win, bg=WHITE, highlightbackground=BORDER, highlightthickness=1, padx=24, pady=20)
    card.pack(fill="both", expand=True, padx=16, pady=16)

    tk.Label(
        card,
        text=title,
        bg=WHITE,
        fg=ERROR if danger else NAVY,
        font=(FONT_FAMILY, 14, "bold"),
        anchor="w",
    ).pack(fill="x")
    tk.Label(
        card,
        text=message,
        bg=WHITE,
        fg=MUTED,
        font=(FONT_FAMILY, 10),
        wraplength=380,
        justify="left",
        anchor="w",
    ).pack(fill="x", pady=(6, 12))

    if details:
        box = tk.Frame(card, bg=BG, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=10)
        box.pack(fill="x", pady=(0, 14))
        for k, v in details:
            row = tk.Frame(box, bg=BG)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=k, bg=BG, fg=MUTED, font=(FONT_FAMILY, 9)).pack(side="left")
            tk.Label(row, text=v, bg=BG, fg=TEXT, font=(FONT_FAMILY, 9, "bold")).pack(side="right")

    btns = tk.Frame(card, bg=WHITE)
    btns.pack(fill="x", pady=(4, 0))

    def accept():
        result["ok"] = True
        win.destroy()

    def cancel():
        win.destroy()

    make_button(btns, "Cancel", cancel, variant="secondary").pack(side="right", padx=(8, 0))
    make_button(
        btns, confirm_text, accept, variant="danger" if danger else "primary"
    ).pack(side="right")

    win.protocol("WM_DELETE_WINDOW", cancel)
    _center_modal(win, parent)
    win.wait_window()
    return result["ok"]


def show_receipt_dialog(parent: tk.Misc, receipt: dict) -> None:
    """Show a formatted simulated transaction receipt modal."""
    win = tk.Toplevel(parent)
    win.title("Transaction Receipt")
    win.configure(bg=BG)
    win.resizable(False, False)

    card = tk.Frame(win, bg=WHITE, highlightbackground=BORDER, highlightthickness=1, padx=24, pady=20)
    card.pack(fill="both", expand=True, padx=16, pady=16)

    tk.Label(
        card, text="CampusBank Receipt", bg=WHITE, fg=NAVY, font=(FONT_FAMILY, 15, "bold")
    ).pack(anchor="w")
    tk.Label(
        card,
        text=f"Reference: {receipt['reference']}  •  Educational Simulator",
        bg=WHITE,
        fg=MUTED,
        font=(FONT_FAMILY, 9),
    ).pack(anchor="w", pady=(2, 12))

    box = tk.Frame(card, bg=BG, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=12)
    box.pack(fill="x", pady=(0, 14))
    fields = [
        ("Account Holder", receipt.get("name", "-")),
        ("Account Number", receipt.get("account_number", "-")),
        ("Type", receipt.get("transaction_type", "-")),
        ("Amount", format_rupees(receipt["amount"])),
        ("Balance After", format_rupees(receipt["balance_after"])),
        ("Related Account", receipt.get("related_account") or "-"),
        ("Date / Time", receipt.get("created_at", "-")),
        ("Note", receipt.get("note") or "-"),
    ]
    for label, val in fields:
        row = tk.Frame(box, bg=BG)
        row.pack(fill="x", pady=3)
        tk.Label(row, text=label, bg=BG, fg=MUTED, font=(FONT_FAMILY, 9)).pack(side="left")
        tk.Label(row, text=val, bg=BG, fg=TEXT, font=(FONT_FAMILY, 9, "bold")).pack(side="right")

    make_button(card, "Close", win.destroy, variant="primary").pack(anchor="e")
    _center_modal(win, parent)


def _center_modal(win: tk.Toplevel, parent: tk.Misc) -> None:
    top = parent.winfo_toplevel()
    win.update_idletasks()
    top.update_idletasks()
    x = top.winfo_rootx() + max(20, (top.winfo_width() - win.winfo_width()) // 2)
    y = top.winfo_rooty() + max(20, (top.winfo_height() - win.winfo_height()) // 2)
    win.geometry(f"+{x}+{y}")
    win.transient(top)
    win.grab_set()


class SidebarShell(tk.Frame):
    """Shared fintech shell with deep-navy sidebar navigation and workspace header."""

    def __init__(
        self,
        parent: tk.Misc,
        role_label: str,
        user_title: str,
        user_subtitle: str,
        nav_items: list[tuple[str, str]],
        on_navigate,
        on_logout,
        on_refresh=None,
    ):
        super().__init__(parent, bg=BG)
        self.on_navigate = on_navigate
        self.nav_buttons: dict[str, tk.Button] = {}
        self.nav_indicators: dict[str, tk.Frame] = {}

        # Left Sidebar
        sidebar = tk.Frame(self, bg=NAVY, width=235)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=NAVY, padx=20, pady=20)
        brand.pack(fill="x")
        tk.Label(
            brand, text="CampusBank", bg=NAVY, fg=WHITE, font=(FONT_FAMILY, 17, "bold")
        ).pack(anchor="w")
        tk.Label(
            brand, text=role_label, bg=NAVY, fg=SIDEBAR_MUTED, font=(FONT_FAMILY, 9)
        ).pack(anchor="w", pady=(2, 0))

        user_box = tk.Frame(sidebar, bg=NAVY_SURFACE, padx=14, pady=12)
        user_box.pack(fill="x", padx=14, pady=(0, 16))
        tk.Label(
            user_box, text=user_title, bg=NAVY_SURFACE, fg=WHITE,
            font=(FONT_FAMILY, 10, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            user_box, text=user_subtitle, bg=NAVY_SURFACE, fg=SIDEBAR_MUTED,
            font=(FONT_FAMILY, 8), anchor="w",
        ).pack(fill="x", pady=(2, 0))

        nav_wrap = tk.Frame(sidebar, bg=NAVY)
        nav_wrap.pack(fill="both", expand=True, padx=10)
        for key, label in nav_items:
            row = tk.Frame(nav_wrap, bg=NAVY)
            row.pack(fill="x", pady=2)
            indicator = tk.Frame(row, bg=NAVY, width=4)
            indicator.pack(side="left", fill="y", padx=(0, 4))
            btn = tk.Button(
                row,
                text=f"  {label}",
                anchor="w",
                bg=NAVY,
                fg=SIDEBAR_MUTED,
                activebackground=NAVY_SURFACE,
                activeforeground=WHITE,
                relief="flat",
                bd=0,
                cursor="hand2",
                padx=10,
                pady=9,
                font=(FONT_FAMILY, 10),
                command=lambda k=key: self.select(k),
            )
            btn.pack(side="left", fill="x", expand=True)
            btn.bind("<Enter>", lambda _e, k=key: self._on_hover(k, True))
            btn.bind("<Leave>", lambda _e, k=key: self._on_hover(k, False))
            self.nav_buttons[key] = btn
            self.nav_indicators[key] = indicator

        footer = tk.Frame(sidebar, bg=NAVY, padx=14, pady=16)
        footer.pack(side="bottom", fill="x")
        tk.Label(
            footer,
            text="Educational Simulator",
            bg=NAVY,
            fg=SIDEBAR_MUTED,
            font=(FONT_FAMILY, 8),
        ).pack(anchor="w", pady=(0, 8))
        logout_btn = tk.Button(
            footer,
            text="Logout",
            command=on_logout,
            bg=NAVY_SURFACE,
            fg=WHITE,
            activebackground=ERROR,
            activeforeground=WHITE,
            relief="flat",
            bd=0,
            cursor="hand2",
            pady=8,
            font=(FONT_FAMILY, 9, "bold"),
        )
        logout_btn.pack(fill="x")

        # Main workspace
        main_area = tk.Frame(self, bg=BG)
        main_area.pack(side="left", fill="both", expand=True)

        header = tk.Frame(
            main_area, bg=WHITE, highlightbackground=BORDER, highlightthickness=1, padx=24, pady=14
        )
        header.pack(fill="x")
        title_col = tk.Frame(header, bg=WHITE)
        title_col.pack(side="left", fill="x", expand=True)
        self.page_title = tk.Label(
            title_col, text="", bg=WHITE, fg=NAVY, font=(FONT_FAMILY, 16, "bold"), anchor="w"
        )
        self.page_title.pack(fill="x")
        self.page_subtitle = tk.Label(
            title_col, text="", bg=WHITE, fg=MUTED, font=(FONT_FAMILY, 9), anchor="w"
        )
        self.page_subtitle.pack(fill="x")

        if on_refresh is not None:
            make_button(
                header, "Refresh", on_refresh, variant="secondary", padx=12, pady=6, font_size=9
            ).pack(side="right")

        self.content_host = tk.Frame(main_area, bg=BG)
        self.content_host.pack(fill="both", expand=True)
        self._active_key: str | None = None

    def _on_hover(self, key: str, entering: bool) -> None:
        if key == self._active_key:
            return
        btn = self.nav_buttons[key]
        btn.configure(bg=NAVY_HOVER if entering else NAVY, fg=WHITE if entering else SIDEBAR_MUTED)

    def set_header(self, title: str, subtitle: str = "") -> None:
        self.page_title.configure(text=title)
        self.page_subtitle.configure(text=subtitle)

    def select(self, key: str) -> None:
        """Activate a sidebar item and invoke the navigation callback."""
        self._active_key = key
        for k, btn in self.nav_buttons.items():
            active = k == key
            btn.configure(
                bg=NAVY_SURFACE if active else NAVY,
                fg=WHITE if active else SIDEBAR_MUTED,
                font=(FONT_FAMILY, 10, "bold" if active else "normal"),
            )
            self.nav_indicators[k].configure(bg=INDIGO if active else NAVY)
        self.on_navigate(key)
