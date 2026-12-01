"""Zero-dependency pure-Python PDF generator for printable monthly statements."""
from datetime import datetime
from pathlib import Path


def _pdf_escape(text: str) -> str:
    """Escape characters for PDF literal strings using WinAnsi/ASCII-safe text."""
    safe = (
        str(text)
        .replace("\u20b9", "Rs. ")
        .replace("\u2014", "-")
        .replace("\u2013", "-")
        .encode("latin-1", errors="replace")
        .decode("latin-1")
    )
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _clip(text: str, max_len: int) -> str:
    s = str(text or "")
    if len(s) <= max_len:
        return s
    return s[: max(1, max_len - 3)] + "..."


def _fmt_rs(amount: int) -> str:
    return f"Rs. {int(amount):,}"


class _PageCanvas:
    """Builds PDF content stream drawing commands for a single A4 page (595x842 pt)."""

    def __init__(self):
        self.ops: list[str] = []

    def rect(
        self, x: float, y: float, w: float, h: float,
        fill_rgb: tuple[float, float, float] | None = None,
        stroke_rgb: tuple[float, float, float] | None = None,
        line_width: float = 0.8,
    ) -> None:
        self.ops.append("q")
        if fill_rgb is not None:
            self.ops.append(f"{fill_rgb[0]:.3f} {fill_rgb[1]:.3f} {fill_rgb[2]:.3f} rg")
        if stroke_rgb is not None:
            self.ops.append(f"{stroke_rgb[0]:.3f} {stroke_rgb[1]:.3f} {stroke_rgb[2]:.3f} RG")
            self.ops.append(f"{line_width:.2f} w")
        op = "B" if (fill_rgb and stroke_rgb) else ("f" if fill_rgb else "S")
        self.ops.append(f"{x:.1f} {y:.1f} {w:.1f} {h:.1f} re {op}")
        self.ops.append("Q")

    def line(self, x1: float, y1: float, x2: float, y2: float, rgb=(0.88, 0.91, 0.94)) -> None:
        self.ops.append(
            f"q {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} RG 0.7 w "
            f"{x1:.1f} {y1:.1f} m {x2:.1f} {y2:.1f} l S Q"
        )

    def text(
        self, x: float, y: float, value: str,
        size: int = 10, bold: bool = False,
        rgb: tuple[float, float, float] = (0.06, 0.09, 0.16),
    ) -> None:
        font = "F2" if bold else "F1"
        escaped = _pdf_escape(value)
        self.ops.append(
            f"BT /{font} {size} Tf {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} rg "
            f"1 0 0 1 {x:.1f} {y:.1f} Tm ({escaped}) Tj ET"
        )

    def stream_bytes(self) -> bytes:
        return "\n".join(self.ops).encode("latin-1")


def _build_pdf_document(pages: list[_PageCanvas]) -> bytes:
    """Assemble a valid PDF 1.4 byte stream with Helvetica (/F1) & Helvetica-Bold (/F2)."""
    objects: list[bytes] = []

    def add_obj(data: bytes) -> int:
        objects.append(data)
        return len(objects)

    f1_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    f2_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

    page_ids: list[int] = []
    pages_placeholder_id = add_obj(b"")  # filled after page objects exist

    for canvas in pages:
        stream = canvas.stream_bytes()
        content_id = add_obj(
            f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
            + stream
            + b"\nendstream"
        )
        page_id = add_obj(
            (
                f"<< /Type /Page /Parent {pages_placeholder_id} 0 R "
                f"/MediaBox [0 0 595 842] "
                f"/Resources << /Font << /F1 {f1_id} 0 R /F2 {f2_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("latin-1")
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[pages_placeholder_id - 1] = (
        f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("latin-1")
    )
    catalog_id = add_obj(
        f"<< /Type /Catalog /Pages {pages_placeholder_id} 0 R >>".encode("latin-1")
    )

    chunks: list[bytes] = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    offsets: list[int] = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(sum(len(c) for c in chunks))
        chunks.append(f"{idx} 0 obj\n".encode("latin-1") + obj + b"\nendobj\n")

    xref_offset = sum(len(c) for c in chunks)
    xref_lines = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1")]
    for off in offsets[1:]:
        xref_lines.append(f"{off:010d} 00000 n \n".encode("latin-1"))

    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("latin-1")
    return b"".join(chunks + xref_lines + [trailer])


def generate_statement_pdf(statement: dict, filepath: str | Path) -> str:
    """Render a printable monthly account statement PDF and return its file path."""
    account = statement["account"]
    month = statement["month"]
    transactions = statement["transactions"]
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")

    navy = (0.063, 0.090, 0.165)
    indigo = (0.310, 0.275, 0.898)
    muted = (0.392, 0.455, 0.545)
    light_bg = (0.961, 0.969, 0.988)
    white = (1.0, 1.0, 1.0)
    border = (0.886, 0.910, 0.941)
    green = (0.086, 0.639, 0.290)
    red = (0.863, 0.149, 0.149)

    pages: list[_PageCanvas] = []

    def new_page(page_num: int, total_pages_placeholder: str = "") -> _PageCanvas:
        c = _PageCanvas()
        c.rect(0, 772, 595, 70, fill_rgb=navy)
        c.text(36, 810, "CampusBank", size=18, bold=True, rgb=white)
        c.text(36, 790, "Monthly Account Statement  |  Educational Banking Simulator", size=9, rgb=(0.75, 0.80, 0.90))
        c.text(435, 808, f"Period: {month}", size=11, bold=True, rgb=white)
        c.text(435, 790, f"Generated: {generated}", size=8, rgb=(0.75, 0.80, 0.90))
        c.text(36, 26, "CampusBank Local Educational Simulator - Simulated records only, not an official bank document.", size=8, rgb=muted)
        if total_pages_placeholder:
            c.text(500, 26, total_pages_placeholder, size=8, rgb=muted)
        return c

    # Compute pagination
    rows_first_page = 16
    rows_next_page = 27
    if len(transactions) <= rows_first_page:
        total_pages = 1
    else:
        rem = len(transactions) - rows_first_page
        total_pages = 1 + (rem + rows_next_page - 1) // rows_next_page

    # Page 1 header & summaries
    p1 = new_page(1, f"Page 1 of {total_pages}")
    p1.rect(36, 680, 523, 76, fill_rgb=light_bg, stroke_rgb=border)
    p1.text(48, 736, f"Account Holder: {_clip(account['name'], 34)}", size=11, bold=True, rgb=navy)
    p1.text(48, 718, f"Student ID: {account['student_id']}    Course: {_clip(account['course'], 24)} (Year {account['year']})", size=9, rgb=muted)
    p1.text(48, 700, f"Email: {_clip(account['email'], 32)}    Phone: {account['phone']}", size=9, rgb=muted)
    p1.text(380, 736, f"Account: {account['account_number']}", size=10, bold=True, rgb=indigo)
    p1.text(380, 718, f"Status: {account['status']}", size=9, bold=True, rgb=green if account["status"] == "ACTIVE" else red)

    # 4 Summary cards
    cards = [
        ("Opening Balance", _fmt_rs(statement["opening_balance"]), muted),
        ("Total Deposits", _fmt_rs(statement["total_deposits"]), green),
        ("Total Withdrawals", _fmt_rs(statement["total_withdrawals"]), red),
        ("Closing Balance", _fmt_rs(statement["closing_balance"]), indigo),
    ]
    card_w = 124
    for idx, (label, val, col) in enumerate(cards):
        cx = 36 + idx * (card_w + 9)
        p1.rect(cx, 608, card_w, 56, fill_rgb=white, stroke_rgb=border)
        p1.text(cx + 10, 646, label, size=8, bold=True, rgb=muted)
        p1.text(cx + 10, 624, val, size=12, bold=True, rgb=col)

    def draw_table_header(c: _PageCanvas, top_y: float) -> float:
        c.rect(36, top_y - 22, 523, 22, fill_rgb=navy)
        c.text(42, top_y - 15, "Date / Time", size=8, bold=True, rgb=white)
        c.text(142, top_y - 15, "Type", size=8, bold=True, rgb=white)
        c.text(235, top_y - 15, "Amount", size=8, bold=True, rgb=white)
        c.text(312, top_y - 15, "Balance", size=8, bold=True, rgb=white)
        c.text(392, top_y - 15, "Counterparty", size=8, bold=True, rgb=white)
        c.text(472, top_y - 15, "Note", size=8, bold=True, rgb=white)
        return top_y - 24

    def draw_rows(c: _PageCanvas, chunk: list[dict], start_y: float) -> None:
        y = start_y
        for idx, tx in enumerate(chunk):
            if idx % 2 == 1:
                c.rect(36, y - 20, 523, 20, fill_rgb=light_bg)
            c.text(42, y - 14, _clip(tx.get("created_at", ""), 19), size=8, rgb=navy)
            c.text(142, y - 14, _clip(tx.get("transaction_type", ""), 15), size=8, bold=True, rgb=indigo)
            c.text(235, y - 14, _fmt_rs(tx["amount"]), size=8, rgb=navy)
            c.text(312, y - 14, _fmt_rs(tx["balance_after"]), size=8, rgb=navy)
            c.text(392, y - 14, _clip(tx.get("related_account") or "-", 13), size=8, rgb=muted)
            c.text(472, y - 14, _clip(tx.get("note") or "-", 17), size=8, rgb=muted)
            c.line(36, y - 20, 559, y - 20)
            y -= 20

    p1.text(36, 582, "Transactions", size=12, bold=True, rgb=navy)
    y_start = draw_table_header(p1, 570)
    if not transactions:
        p1.text(42, y_start - 20, f"No transactions recorded during {month}.", size=10, rgb=muted)
        pages.append(p1)
    else:
        draw_rows(p1, transactions[:rows_first_page], y_start)
        pages.append(p1)
        idx = rows_first_page
        page_num = 2
        while idx < len(transactions):
            px = new_page(page_num, f"Page {page_num} of {total_pages}")
            px.text(36, 748, f"Transactions (continued) — {account['account_number']} ({month})", size=11, bold=True, rgb=navy)
            ys = draw_table_header(px, 734)
            draw_rows(px, transactions[idx : idx + rows_next_page], ys)
            pages.append(px)
            idx += rows_next_page
            page_num += 1

    target = Path(filepath)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(_build_pdf_document(pages))
    return str(target)
