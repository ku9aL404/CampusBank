"""CampusBank business logic. All amounts are whole rupees (integers)."""
import csv
from datetime import datetime, timedelta
from pathlib import Path
import secrets
import hashlib
import hmac
import sqlite3
from database import create_backup, get_connection, restore_backup, validate_backup
from pdf_statement import generate_statement_pdf


# Password and PIN security helpers
PIN_ITERATIONS = 240_000


def hash_secret(secret: str) -> tuple[str, str]:
    """Create a random salt and a PBKDF2-SHA256 hash for a PIN/password."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, PIN_ITERATIONS)
    return salt.hex(), digest.hex()


def verify_secret(secret: str, salt_hex: str, expected_hash: str) -> bool:
    """Check a PIN/password safely using constant-time comparison."""
    salt = bytes.fromhex(salt_hex)
    digest = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, PIN_ITERATIONS).hex()
    return hmac.compare_digest(digest, expected_hash)


def validate_pin(pin: str) -> None:
    if not pin.isdigit() or not 4 <= len(pin) <= 8:
        raise ValueError("PIN must contain 4 to 8 digits.")


def validate_admin_password(password: str) -> None:
    if len(password) < 10:
        raise ValueError("Admin password must be at least 10 characters long.")

CREDIT_TYPES = {"OPENING_DEPOSIT", "DEPOSIT", "TRANSFER_IN"}
DEBIT_TYPES = {"WITHDRAWAL", "TRANSFER_OUT", "COLLEGE_FEE"}


def now_text() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")


def parse_whole_amount(raw: str, field_name: str = "Amount", allow_zero: bool = False) -> int:
    """Parse a whole-rupee integer string with user-friendly validation errors."""
    text = str(raw).strip()
    if not text:
        raise ValueError(f"{field_name} is required.")
    if not text.isdigit():
        raise ValueError(f"{field_name} must be a whole number in rupees (digits only).")
    value = int(text)
    if not allow_zero and value <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")
    return value


def _positive_amount(amount: int) -> None:
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise ValueError("Amount must be a positive whole number of rupees.")


def _active_account(conn, account_number: str):
    row = conn.execute(
        "SELECT * FROM accounts WHERE account_number = ?", (account_number.strip().upper(),)
    ).fetchone()
    if row is None:
        raise ValueError("Account was not found.")
    if row["status"] != "ACTIVE":
        raise ValueError(f"This account is {row['status'].lower()} and cannot transact.")
    return row


def _new_account_number(conn) -> str:
    for _ in range(20):
        candidate = "CB" + secrets.token_hex(4).upper()
        if conn.execute(
            "SELECT 1 FROM accounts WHERE account_number = ?", (candidate,)
        ).fetchone() is None:
            return candidate
    raise RuntimeError("Could not generate a unique account number. Try again.")


def register_student(student_id: str, name: str, course: str, year: int,
                     email: str, phone: str, pin: str,
                     opening_deposit: int = 0,
                     security_question: str = "",
                     security_answer: str = "") -> str:
    """Create a student and account; return the generated account number."""
    student_id = student_id.strip().upper()
    name, course = name.strip(), course.strip()
    if not all((student_id, name, course, email.strip(), phone.strip())):
        raise ValueError("All student fields are required.")
    email, phone = _validate_contact(email, phone)
    if isinstance(year, bool) or not isinstance(year, int) or not 1 <= year <= 8:
        raise ValueError("Year must be a number between 1 and 8.")
    validate_pin(pin)
    if isinstance(opening_deposit, bool) or not isinstance(opening_deposit, int) or opening_deposit < 0:
        raise ValueError("Opening deposit cannot be negative.")
    salt, pin_hash = hash_secret(pin)
    security_question = security_question.strip()
    security_answer = security_answer.strip().lower()
    answer_salt = answer_hash = ""
    if security_question or security_answer:
        if not security_question or not security_answer:
            raise ValueError("Choose a security question and enter your answer.")
        answer_salt, answer_hash = hash_secret(security_answer)
    created = now_text()
    try:
        with get_connection() as conn:
            account_number = _new_account_number(conn)
            conn.execute(
                "INSERT INTO students VALUES (?, ?, ?, ?, ?, ?, ?)",
                (student_id, name, course, year, email, phone, created),
            )
            conn.execute(
                """INSERT INTO accounts
                   (account_number, student_id, balance, pin_salt, pin_hash,
                    security_question, security_answer_salt, security_answer_hash,
                    status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?)""",
                (account_number, student_id, opening_deposit, salt, pin_hash,
                 security_question, answer_salt, answer_hash, created),
            )
            if opening_deposit > 0:
                conn.execute(
                    """INSERT INTO transactions
                       (account_number, transaction_type, amount, balance_after,
                        related_account, note, created_at)
                       VALUES (?, 'OPENING_DEPOSIT', ?, ?, NULL, 'Opening deposit', ?)""",
                    (account_number, opening_deposit, opening_deposit, created),
                )
    except sqlite3.IntegrityError as exc:
        raise ValueError("A student with this Student ID or email already exists.") from exc
    return account_number


def authenticate_student(account_number: str, pin: str) -> dict:
    with get_connection() as conn:
        row = conn.execute(
            """SELECT a.*, s.student_id, s.name, s.course, s.year, s.email, s.phone
               FROM accounts a JOIN students s ON s.student_id = a.student_id
               WHERE a.account_number = ?""",
            (account_number.strip().upper(),),
        ).fetchone()
    if row is None or not verify_secret(pin, row["pin_salt"], row["pin_hash"]):
        raise ValueError("Incorrect account number or PIN.")
    if row["status"] != "ACTIVE":
        raise ValueError(f"This account is {row['status'].lower()}.")
    return dict(row)


def create_admin(username: str, password: str) -> None:
    username = username.strip()
    if len(username) < 3:
        raise ValueError("Admin username must be at least 3 characters.")
    if len(password) < 10:
        raise ValueError("Admin password must be at least 10 characters.")
    salt, digest = hash_secret(password)
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO admins VALUES (?, ?, ?, ?)",
            (username, salt, digest, now_text()),
        )


def admin_exists() -> bool:
    with get_connection() as conn:
        return conn.execute("SELECT 1 FROM admins LIMIT 1").fetchone() is not None


def authenticate_admin(username: str, password: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM admins WHERE username = ?", (username.strip(),)
        ).fetchone()
    return bool(row and verify_secret(password, row["password_salt"], row["password_hash"]))


def get_account(account_number: str) -> dict:
    with get_connection() as conn:
        row = conn.execute(
            """SELECT a.account_number, a.balance, a.status, a.created_at,
                      s.student_id, s.name, s.course, s.year, s.email, s.phone
               FROM accounts a JOIN students s ON s.student_id = a.student_id
               WHERE a.account_number = ?""", (account_number.strip().upper(),)
        ).fetchone()
    if row is None:
        raise ValueError("Account was not found.")
    return dict(row)


def deposit(account_number: str, amount: int) -> int:
    _positive_amount(amount)
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        account = _active_account(conn, account_number)
        new_balance = account["balance"] + amount
        conn.execute("UPDATE accounts SET balance = ? WHERE account_number = ?",
                     (new_balance, account["account_number"]))
        conn.execute(
            """INSERT INTO transactions
               (account_number, transaction_type, amount, balance_after, note, created_at)
               VALUES (?, 'DEPOSIT', ?, ?, 'Cash deposit simulation', ?)""",
            (account["account_number"], amount, new_balance, now_text()),
        )
    return new_balance


def withdraw(account_number: str, amount: int, note: str = "Cash withdrawal simulation") -> int:
    _positive_amount(amount)
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        account = _active_account(conn, account_number)
        if amount > account["balance"]:
            raise ValueError("Insufficient balance.")
        new_balance = account["balance"] - amount
        conn.execute("UPDATE accounts SET balance = ? WHERE account_number = ?",
                     (new_balance, account["account_number"]))
        conn.execute(
            """INSERT INTO transactions
               (account_number, transaction_type, amount, balance_after, note, created_at)
               VALUES (?, 'WITHDRAWAL', ?, ?, ?, ?)""",
            (account["account_number"], amount, new_balance, note, now_text()),
        )
    return new_balance


def transfer(sender_number: str, receiver_number: str, amount: int) -> tuple[int, int]:
    _positive_amount(amount)
    sender_number, receiver_number = sender_number.strip().upper(), receiver_number.strip().upper()
    if sender_number == receiver_number:
        raise ValueError("Sender and receiver must be different accounts.")
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        sender = _active_account(conn, sender_number)
        receiver = _active_account(conn, receiver_number)
        if amount > sender["balance"]:
            raise ValueError("Insufficient balance.")
        sender_balance = sender["balance"] - amount
        receiver_balance = receiver["balance"] + amount
        conn.execute("UPDATE accounts SET balance = ? WHERE account_number = ?",
                     (sender_balance, sender_number))
        conn.execute("UPDATE accounts SET balance = ? WHERE account_number = ?",
                     (receiver_balance, receiver_number))
        created = now_text()
        conn.execute(
            """INSERT INTO transactions
               (account_number, transaction_type, amount, balance_after,
                related_account, note, created_at)
               VALUES (?, 'TRANSFER_OUT', ?, ?, ?, 'Transfer sent', ?)""",
            (sender_number, amount, sender_balance, receiver_number, created),
        )
        conn.execute(
            """INSERT INTO transactions
               (account_number, transaction_type, amount, balance_after,
                related_account, note, created_at)
               VALUES (?, 'TRANSFER_IN', ?, ?, ?, 'Transfer received', ?)""",
            (receiver_number, amount, receiver_balance, sender_number, created),
        )
    return sender_balance, receiver_balance


def change_pin(account_number: str, old_pin: str, new_pin: str) -> None:
    validate_pin(new_pin)
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM accounts WHERE account_number = ?",
                           (account_number.strip().upper(),)).fetchone()
        if row is None or row["status"] != "ACTIVE":
            raise ValueError("Active account was not found.")
        if not verify_secret(old_pin, row["pin_salt"], row["pin_hash"]):
            raise ValueError("Current PIN is incorrect.")
        salt, digest = hash_secret(new_pin)
        conn.execute("UPDATE accounts SET pin_salt = ?, pin_hash = ? WHERE account_number = ?",
                     (salt, digest, row["account_number"]))


def transaction_history(
    account_number: str,
    limit: int = 100,
    search: str = "",
    tx_type: str = "",
) -> list[dict]:
    """Return transactions for one account, with optional search and type filter."""
    clauses = ["account_number = ?"]
    params: list[object] = [account_number.strip().upper()]
    tx_filter = tx_type.strip().upper()
    if tx_filter and tx_filter != "ALL":
        clauses.append("transaction_type = ?")
        params.append(tx_filter)
    term = search.strip()
    if term:
        like = f"%{term}%"
        clauses.append(
            "(transaction_type LIKE ? OR COALESCE(related_account, '') LIKE ? "
            "OR note LIKE ? OR created_at LIKE ? OR CAST(amount AS TEXT) LIKE ?)"
        )
        params.extend([like, like, like, like, like])
    params.append(max(1, min(int(limit), 500)))
    sql = (
        "SELECT transaction_id, transaction_type, amount, balance_after, "
        "related_account, note, created_at "
        f"FROM transactions WHERE {' AND '.join(clauses)} "
        "ORDER BY transaction_id DESC LIMIT ?"
    )
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def get_transaction_receipt(account_number: str, transaction_id: int) -> dict:
    """Fetch a single transaction receipt strictly scoped to the owning account."""
    acct = account_number.strip().upper()
    with get_connection() as conn:
        row = conn.execute(
            """SELECT t.transaction_id, t.account_number, t.transaction_type,
                      t.amount, t.balance_after, t.related_account, t.note,
                      t.created_at, s.name, s.course, s.year
               FROM transactions t
               JOIN accounts a ON a.account_number = t.account_number
               JOIN students s ON s.student_id = a.student_id
               WHERE t.account_number = ? AND t.transaction_id = ?""",
            (acct, int(transaction_id)),
        ).fetchone()
    if row is None:
        raise ValueError("Receipt record was not found for this account.")
    data = dict(row)
    data["reference"] = f"CB-TXN-{int(data['transaction_id']):06d}"
    return data


def _validate_month(month: str) -> str:
    target = month.strip() or datetime.now().strftime("%Y-%m")
    try:
        datetime.strptime(target, "%Y-%m")
    except ValueError as exc:
        raise ValueError("Month must use YYYY-MM format (for example 2026-11).") from exc
    return target


def _signed_delta(tx: dict) -> int:
    return tx["amount"] if tx["transaction_type"] in CREDIT_TYPES else -tx["amount"]


def student_statement(account_number: str, month: str = "") -> dict:
    """Compute monthly statement totals and chronological transactions for an account."""
    target_month = _validate_month(month)
    account = get_account(account_number)
    acct = account["account_number"]

    with get_connection() as conn:
        month_rows = conn.execute(
            """SELECT transaction_id, transaction_type, amount, balance_after,
                      related_account, note, created_at
               FROM transactions
               WHERE account_number = ? AND substr(created_at, 1, 7) = ?
               ORDER BY transaction_id ASC""",
            (acct, target_month),
        ).fetchall()
        prev_row = conn.execute(
            """SELECT balance_after
               FROM transactions
               WHERE account_number = ? AND substr(created_at, 1, 7) < ?
               ORDER BY transaction_id DESC LIMIT 1""",
            (acct, target_month),
        ).fetchone()
        later_row = conn.execute(
            """SELECT transaction_type, amount, balance_after
               FROM transactions
               WHERE account_number = ? AND substr(created_at, 1, 7) > ?
               ORDER BY transaction_id ASC LIMIT 1""",
            (acct, target_month),
        ).fetchone()

    transactions = [dict(r) for r in month_rows]
    if prev_row is not None:
        opening_balance = prev_row["balance_after"]
    elif transactions:
        opening_balance = transactions[0]["balance_after"] - _signed_delta(transactions[0])
    elif later_row is not None:
        later_dict = dict(later_row)
        opening_balance = later_dict["balance_after"] - _signed_delta(later_dict)
    elif account["created_at"][:7] <= target_month:
        opening_balance = account["balance"]
    else:
        opening_balance = 0

    total_deposits = sum(
        tx["amount"] for tx in transactions if tx["transaction_type"] in CREDIT_TYPES
    )
    total_withdrawals = sum(
        tx["amount"] for tx in transactions if tx["transaction_type"] in DEBIT_TYPES
    )
    closing_balance = opening_balance + total_deposits - total_withdrawals
    return {
        "account": account,
        "month": target_month,
        "opening_balance": opening_balance,
        "total_deposits": total_deposits,
        "total_withdrawals": total_withdrawals,
        "closing_balance": closing_balance,
        "transactions": transactions,
    }


def student_overview_data(account_number: str) -> dict:
    """Fetch fresh student dashboard overview data in one structured payload."""
    account = get_account(account_number)
    sid = account["student_id"]
    recent_tx = transaction_history(account["account_number"], limit=5)
    spending = expense_summary(sid)
    reminders = fee_reminders(sid)
    budgets = budget_status(sid)
    prefs = get_student_preferences(sid)
    pending_fees = reminders["overdue"] + reminders["due_soon"] + reminders["upcoming"]
    return {
        "account": account,
        "recent_transactions": recent_tx,
        "expense_summary": spending,
        "pending_fees": pending_fees,
        "pending_fees_total": reminders["total_pending_amount"],
        "fee_reminders": reminders,
        "budget_status": budgets,
        "preferences": prefs,
    }


def export_statement_pdf(account_number: str, month: str, filepath: str) -> str:
    """Generate a printable monthly PDF statement for the given account and month."""
    stmt = student_statement(account_number, month)
    return generate_statement_pdf(stmt, filepath)


def export_csv(filepath: str, headers: list[str], rows: list[dict], keys: list[str]) -> str:
    """Write selected columns of dict rows to a UTF-8 CSV file."""
    target = Path(filepath)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for row in rows:
            writer.writerow([
                "" if row.get(k) is None else row.get(k) for k in keys
            ])
    return str(target)


def add_expense(student_id: str, category: str, amount: int, description: str = "") -> None:
    _positive_amount(amount)
    category, description = category.strip(), description.strip()
    if not category:
        raise ValueError("Enter an expense category.")
    with get_connection() as conn:
        exists = conn.execute("SELECT 1 FROM students WHERE student_id = ?",
                              (student_id.strip().upper(),)).fetchone()
        if not exists:
            raise ValueError("Student was not found.")
        conn.execute(
            "INSERT INTO expenses (student_id, category, amount, description, created_at) VALUES (?, ?, ?, ?, ?)",
            (student_id.strip().upper(), category, amount, description, now_text()),
        )


def list_expenses(student_id: str, limit: int = 100) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT expense_id, category, amount, description, created_at
               FROM expenses WHERE student_id = ?
               ORDER BY expense_id DESC LIMIT ?""",
            (student_id.strip().upper(), max(1, min(int(limit), 500))),
        ).fetchall()
    return [dict(row) for row in rows]


def expense_summary(student_id: str) -> dict:
    month = datetime.now().strftime("%Y-%m")
    with get_connection() as conn:
        total = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE student_id = ? AND substr(created_at, 1, 7) = ?",
            (student_id.strip().upper(), month),
        ).fetchone()[0]
        rows = conn.execute(
            """SELECT category, SUM(amount) AS total FROM expenses
               WHERE student_id = ? AND substr(created_at, 1, 7) = ?
               GROUP BY category ORDER BY total DESC""",
            (student_id.strip().upper(), month),
        ).fetchall()
    return {"month": month, "total": total, "categories": [dict(row) for row in rows]}


def list_fees(student_id: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT payment_id, payment_type, amount, status, due_date, paid_at
               FROM college_payments WHERE student_id = ? ORDER BY payment_id DESC""",
            (student_id.strip().upper(),),
        ).fetchall()
    return [dict(row) for row in rows]


def _record_audit(
    conn,
    admin_username: str,
    action: str,
    target_type: str = "",
    target_id: str = "",
    details: str = "",
) -> None:
    actor = admin_username.strip()
    if not actor:
        return
    conn.execute(
        """INSERT INTO audit_logs
           (admin_username, action, target_type, target_id, details, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (actor, action.strip().upper(), target_type, str(target_id), details, now_text()),
    )


def log_admin_action(
    admin_username: str,
    action: str,
    target_type: str = "",
    target_id: str = "",
    details: str = "",
) -> None:
    """Record an administrative action in the audit log."""
    actor = admin_username.strip()
    if not actor:
        raise ValueError("Admin username is required for audit logging.")
    with get_connection() as conn:
        _record_audit(conn, actor, action, target_type, target_id, details)


def list_audit_logs(limit: int = 250, search: str = "", action: str = "") -> list[dict]:
    """Return administrative audit log entries with optional search and action filter."""
    clauses = ["1 = 1"]
    params: list[object] = []
    act = action.strip().upper()
    if act and act != "ALL":
        clauses.append("action = ?")
        params.append(act)
    term = search.strip()
    if term:
        like = f"%{term}%"
        clauses.append(
            "(admin_username LIKE ? OR action LIKE ? OR target_type LIKE ? "
            "OR target_id LIKE ? OR details LIKE ?)"
        )
        params.extend([like, like, like, like, like])
    params.append(max(1, min(int(limit), 500)))
    sql = (
        "SELECT log_id, created_at, admin_username, action, target_type, target_id, details "
        f"FROM audit_logs WHERE {' AND '.join(clauses)} "
        "ORDER BY log_id DESC LIMIT ?"
    )
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def _validate_contact(email: str, phone: str) -> tuple[str, str]:
    clean_email = email.strip().lower()
    clean_phone = phone.strip()
    local, sep, domain = clean_email.partition("@")
    if (
        not sep
        or not local
        or not domain
        or any(ch.isspace() for ch in clean_email)
        or "@" in domain
        or "." not in domain
        or domain.startswith(".")
        or domain.endswith(".")
        or ".." in domain
    ):
        raise ValueError("Enter a valid email address.")
    if not clean_phone.isdigit() or not 8 <= len(clean_phone) <= 15:
        raise ValueError("Phone number must contain 8 to 15 digits.")
    return clean_email, clean_phone


def update_student_profile(student_id: str, email: str, phone: str) -> dict:
    """Update student contact information with duplicate-email protection."""
    sid = student_id.strip().upper()
    clean_email, clean_phone = _validate_contact(email, phone)
    with get_connection() as conn:
        exists = conn.execute("SELECT 1 FROM students WHERE student_id = ?", (sid,)).fetchone()
        if not exists:
            raise ValueError("Student was not found.")
        try:
            conn.execute(
                "UPDATE students SET email = ?, phone = ? WHERE student_id = ?",
                (clean_email, clean_phone, sid),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError("This email address is already used by another student.") from exc
        row = conn.execute("SELECT * FROM students WHERE student_id = ?", (sid,)).fetchone()
    return dict(row)


def get_student_preferences(student_id: str) -> dict:
    """Return notification/budget preferences for a student, using defaults if unset."""
    sid = student_id.strip().upper()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM student_preferences WHERE student_id = ?", (sid,)
        ).fetchone()
    if row is not None:
        return dict(row)
    return {
        "student_id": sid,
        "budget_warning_pct": 80,
        "fee_reminder_days": 7,
        "low_balance_alert": 500,
        "updated_at": "",
    }


def update_student_preferences(
    student_id: str,
    budget_warning_pct: int,
    fee_reminder_days: int,
    low_balance_alert: int,
) -> dict:
    """Validate and save student alert/budget preferences."""
    sid = student_id.strip().upper()
    if isinstance(budget_warning_pct, bool) or not isinstance(budget_warning_pct, int) or not 50 <= budget_warning_pct <= 95:
        raise ValueError("Budget warning threshold must be between 50% and 95%.")
    if isinstance(fee_reminder_days, bool) or not isinstance(fee_reminder_days, int) or not 1 <= fee_reminder_days <= 30:
        raise ValueError("Fee reminder lead days must be between 1 and 30.")
    if isinstance(low_balance_alert, bool) or not isinstance(low_balance_alert, int) or low_balance_alert < 0:
        raise ValueError("Low balance alert cannot be negative.")
    updated = now_text()
    with get_connection() as conn:
        exists = conn.execute("SELECT 1 FROM students WHERE student_id = ?", (sid,)).fetchone()
        if not exists:
            raise ValueError("Student was not found.")
        conn.execute(
            """INSERT INTO student_preferences
               (student_id, budget_warning_pct, fee_reminder_days, low_balance_alert, updated_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(student_id) DO UPDATE SET
                   budget_warning_pct = excluded.budget_warning_pct,
                   fee_reminder_days = excluded.fee_reminder_days,
                   low_balance_alert = excluded.low_balance_alert,
                   updated_at = excluded.updated_at""",
            (sid, budget_warning_pct, fee_reminder_days, low_balance_alert, updated),
        )
    return get_student_preferences(sid)


def set_budget(student_id: str, category: str, limit_amount: int, month: str = "") -> None:
    """Set or update a monthly overall ('OVERALL') or category spending budget."""
    _positive_amount(limit_amount)
    sid = student_id.strip().upper()
    target_month = _validate_month(month)
    cat = category.strip()
    if not cat:
        raise ValueError("Select a budget category or OVERALL.")
    if cat.upper() == "OVERALL":
        cat = "OVERALL"
    with get_connection() as conn:
        exists = conn.execute("SELECT 1 FROM students WHERE student_id = ?", (sid,)).fetchone()
        if not exists:
            raise ValueError("Student was not found.")
        conn.execute(
            """INSERT INTO budgets (student_id, month, category, limit_amount, updated_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(student_id, month, category) DO UPDATE SET
                   limit_amount = excluded.limit_amount,
                   updated_at = excluded.updated_at""",
            (sid, target_month, cat, limit_amount, now_text()),
        )


def delete_budget(student_id: str, category: str, month: str = "") -> None:
    """Remove a configured budget entry for the given month/category."""
    sid = student_id.strip().upper()
    target_month = _validate_month(month)
    cat = "OVERALL" if category.strip().upper() == "OVERALL" else category.strip()
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM budgets WHERE student_id = ? AND month = ? AND category = ?",
            (sid, target_month, cat),
        )


def _evaluate_budget_item(category: str, limit_amount: int, spent: int, warning_pct: int) -> dict:
    pct = int(round((spent / limit_amount) * 100)) if limit_amount > 0 else 0
    if spent > limit_amount:
        status = "EXCEEDED"
    elif pct >= warning_pct:
        status = "WARNING"
    else:
        status = "OK"
    return {
        "category": category,
        "limit": limit_amount,
        "spent": spent,
        "remaining": limit_amount - spent,
        "pct": pct,
        "status": status,
    }


def budget_status(student_id: str, month: str = "") -> dict:
    """Compute monthly spending progress and warnings against configured budgets."""
    sid = student_id.strip().upper()
    target_month = _validate_month(month)
    prefs = get_student_preferences(sid)
    warn_pct = prefs["budget_warning_pct"]

    with get_connection() as conn:
        budget_rows = conn.execute(
            """SELECT category, limit_amount
               FROM budgets WHERE student_id = ? AND month = ?
               ORDER BY CASE WHEN category = 'OVERALL' THEN 0 ELSE 1 END, category""",
            (sid, target_month),
        ).fetchall()
        total_spent = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE student_id = ? AND substr(created_at, 1, 7) = ?",
            (sid, target_month),
        ).fetchone()[0]
        cat_rows = conn.execute(
            """SELECT category, COALESCE(SUM(amount), 0) AS total
               FROM expenses WHERE student_id = ? AND substr(created_at, 1, 7) = ?
               GROUP BY category""",
            (sid, target_month),
        ).fetchall()

    spent_by_cat = {r["category"].lower(): r["total"] for r in cat_rows}
    overall = None
    categories = []
    warnings = []

    for row in budget_rows:
        cat = row["category"]
        limit_amt = row["limit_amount"]
        if cat == "OVERALL":
            item = _evaluate_budget_item("OVERALL", limit_amt, total_spent, warn_pct)
            overall = item
            label = "Monthly overall budget"
        else:
            spent = spent_by_cat.get(cat.lower(), 0)
            item = _evaluate_budget_item(cat, limit_amt, spent, warn_pct)
            categories.append(item)
            label = f"{cat} budget"

        if item["status"] == "EXCEEDED":
            warnings.append(
                f"{label} exceeded: spent ₹{item['spent']:,} of ₹{item['limit']:,} ({item['pct']}%)."
            )
        elif item["status"] == "WARNING":
            warnings.append(
                f"{label} at {item['pct']}% (₹{item['spent']:,} of ₹{item['limit']:,})."
            )

    return {
        "month": target_month,
        "warning_pct": warn_pct,
        "total_spent": total_spent,
        "overall": overall,
        "categories": categories,
        "warnings": warnings,
    }


def fee_reminders(student_id: str, today_str: str = "") -> dict:
    """Classify pending college fees into OVERDUE, DUE_SOON, and UPCOMING reminders."""
    sid = student_id.strip().upper()
    prefs = get_student_preferences(sid)
    lead_days = prefs["fee_reminder_days"]
    today_date = (
        datetime.strptime(today_str.strip(), "%Y-%m-%d").date()
        if today_str.strip()
        else datetime.now().date()
    )
    soon_cutoff = today_date + timedelta(days=lead_days)

    overdue, due_soon, upcoming = [], [], []
    for fee in list_fees(sid):
        if fee["status"] != "PENDING":
            continue
        due_raw = (fee.get("due_date") or "").strip()
        item = dict(fee)
        if due_raw:
            try:
                due_d = datetime.strptime(due_raw, "%Y-%m-%d").date()
                days_left = (due_d - today_date).days
                item["days_left"] = days_left
                if due_d < today_date:
                    item["urgency"] = "OVERDUE"
                    overdue.append(item)
                elif due_d <= soon_cutoff:
                    item["urgency"] = "DUE_SOON"
                    due_soon.append(item)
                else:
                    item["urgency"] = "UPCOMING"
                    upcoming.append(item)
                continue
            except ValueError:
                pass
        item["days_left"] = None
        item["urgency"] = "UPCOMING"
        upcoming.append(item)

    alerts = []
    if overdue:
        alerts.append(
            f"{len(overdue)} overdue fee(s) totaling ₹{sum(f['amount'] for f in overdue):,}."
        )
    if due_soon:
        alerts.append(
            f"{len(due_soon)} fee(s) due within {lead_days} day(s) totaling ₹{sum(f['amount'] for f in due_soon):,}."
        )

    pending_all = overdue + due_soon + upcoming
    return {
        "lead_days": lead_days,
        "overdue": overdue,
        "due_soon": due_soon,
        "upcoming": upcoming,
        "total_pending_count": len(pending_all),
        "total_pending_amount": sum(f["amount"] for f in pending_all),
        "alerts": alerts,
    }


def create_fee(
    student_id: str,
    payment_type: str,
    amount: int,
    due_date: str = "",
    admin_username: str = "",
) -> int:
    _positive_amount(amount)
    payment_type = payment_type.strip()
    if not payment_type:
        raise ValueError("Enter a fee type.")
    due_date = due_date.strip()
    if due_date:
        try:
            datetime.strptime(due_date, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("Due date must use YYYY-MM-DD format.") from exc
    sid = student_id.strip().upper()
    with get_connection() as conn:
        exists = conn.execute("SELECT 1 FROM students WHERE student_id = ?", (sid,)).fetchone()
        if not exists:
            raise ValueError("Student ID was not found.")
        cursor = conn.execute(
            """INSERT INTO college_payments
               (student_id, payment_type, amount, status, due_date)
               VALUES (?, ?, ?, 'PENDING', ?)""",
            (sid, payment_type, amount, due_date),
        )
        fee_id = cursor.lastrowid
        _record_audit(
            conn,
            admin_username,
            "FEE_CREATED",
            "FEE",
            str(fee_id),
            f"Assigned '{payment_type}' (₹{amount:,}) to {sid}" + (f" due {due_date}" if due_date else ""),
        )
        return fee_id


def update_fee(
    payment_id: int,
    payment_type: str,
    amount: int,
    due_date: str = "",
    admin_username: str = "",
) -> dict:
    """Update a PENDING college fee record and log the administrative modification."""
    _positive_amount(amount)
    clean_type = payment_type.strip()
    if not clean_type:
        raise ValueError("Enter a fee type.")
    clean_due = due_date.strip()
    if clean_due:
        try:
            datetime.strptime(clean_due, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("Due date must use YYYY-MM-DD format.") from exc
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM college_payments WHERE payment_id = ?", (int(payment_id),)
        ).fetchone()
        if row is None:
            raise ValueError("Fee record was not found.")
        if row["status"] == "PAID":
            raise ValueError("Paid fee records cannot be modified.")
        conn.execute(
            """UPDATE college_payments
               SET payment_type = ?, amount = ?, due_date = ?
               WHERE payment_id = ?""",
            (clean_type, amount, clean_due, int(payment_id)),
        )
        _record_audit(
            conn,
            admin_username,
            "FEE_UPDATED",
            "FEE",
            str(payment_id),
            (
                f"Updated fee for {row['student_id']}: "
                f"{row['payment_type']} (₹{row['amount']:,}) -> {clean_type} (₹{amount:,})"
            ),
        )
        updated = conn.execute(
            "SELECT * FROM college_payments WHERE payment_id = ?", (int(payment_id),)
        ).fetchone()
    return dict(updated)


def pay_fee(account_number: str, payment_id: int) -> int:
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        account = _active_account(conn, account_number)
        fee = conn.execute(
            "SELECT * FROM college_payments WHERE payment_id = ? AND student_id = ?",
            (int(payment_id), account["student_id"]),
        ).fetchone()
        if fee is None:
            raise ValueError("Fee record was not found for this student.")
        if fee["status"] == "PAID":
            raise ValueError("This fee has already been paid.")
        amount = fee["amount"]
        if amount > account["balance"]:
            raise ValueError("Insufficient balance to pay this fee.")
        new_balance = account["balance"] - amount
        created = now_text()
        conn.execute("UPDATE accounts SET balance = ? WHERE account_number = ?",
                     (new_balance, account["account_number"]))
        conn.execute(
            """INSERT INTO transactions
               (account_number, transaction_type, amount, balance_after,
                related_account, note, created_at)
               VALUES (?, 'COLLEGE_FEE', ?, ?, NULL, ?, ?)""",
            (account["account_number"], amount, new_balance,
             f"Fee #{payment_id}: {fee['payment_type']}", created),
        )
        conn.execute("UPDATE college_payments SET status = 'PAID', paid_at = ? WHERE payment_id = ?",
                     (created, payment_id))
    return new_balance


def list_students(search: str = "") -> list[dict]:
    term = f"%{search.strip()}%"
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT s.student_id, s.name, s.course, s.year, s.email, s.phone,
                      a.account_number, a.balance, a.status
               FROM students s JOIN accounts a ON a.student_id = s.student_id
               WHERE s.student_id LIKE ? OR s.name LIKE ? OR a.account_number LIKE ?
               ORDER BY s.name""", (term, term, term)
        ).fetchall()
    return [dict(row) for row in rows]


def set_account_status(account_number: str, status: str, admin_username: str = "") -> None:
    status = status.upper()
    if status not in {"ACTIVE", "BLOCKED", "CLOSED"}:
        raise ValueError("Status must be ACTIVE, BLOCKED, or CLOSED.")
    acct = account_number.strip().upper()
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT status FROM accounts WHERE account_number = ?", (acct,)
        ).fetchone()
        if existing is None:
            raise ValueError("Account was not found.")
        old_status = existing["status"]
        conn.execute("UPDATE accounts SET status = ? WHERE account_number = ?", (status, acct))
        _record_audit(
            conn,
            admin_username,
            "ACCOUNT_STATUS_CHANGED",
            "ACCOUNT",
            acct,
            f"Changed account status from {old_status} to {status}",
        )


def create_admin_backup(destination: str, admin_username: str = "") -> str:
    """Create a validated SQLite backup and record an audit entry."""
    saved_path = create_backup(destination)
    if admin_username.strip():
        log_admin_action(
            admin_username,
            "BACKUP_CREATED",
            "DATABASE",
            Path(saved_path).name,
            f"Created backup at {saved_path}",
        )
    return saved_path


def inspect_backup_file(source: str) -> dict:
    """Validate a backup file before confirming a restore."""
    return validate_backup(source)


def restore_admin_backup(source: str, admin_username: str = "") -> dict:
    """Validate and restore a SQLite backup, then record an audit entry."""
    summary = restore_backup(source)
    if admin_username.strip():
        log_admin_action(
            admin_username,
            "BACKUP_RESTORED",
            "DATABASE",
            Path(source).name,
            (
                f"Restored backup ({summary['students']} students, "
                f"{summary['transactions']} transactions)"
            ),
        )
    return summary


def all_transactions(
    limit: int = 200,
    search: str = "",
    tx_type: str = "",
) -> list[dict]:
    """Return transactions across all accounts, with optional search and type filter."""
    clauses = ["1 = 1"]
    params: list[object] = []
    tx_filter = tx_type.strip().upper()
    if tx_filter and tx_filter != "ALL":
        clauses.append("t.transaction_type = ?")
        params.append(tx_filter)
    term = search.strip()
    if term:
        like = f"%{term}%"
        clauses.append(
            "(t.account_number LIKE ? OR s.name LIKE ? OR s.student_id LIKE ? "
            "OR COALESCE(t.related_account, '') LIKE ? OR t.note LIKE ?)"
        )
        params.extend([like, like, like, like, like])
    params.append(max(1, min(int(limit), 500)))
    sql = (
        "SELECT t.transaction_id, t.account_number, s.student_id, s.name, "
        "t.transaction_type, t.amount, t.balance_after, t.related_account, "
        "t.note, t.created_at "
        "FROM transactions t "
        "JOIN accounts a ON a.account_number = t.account_number "
        "JOIN students s ON s.student_id = a.student_id "
        f"WHERE {' AND '.join(clauses)} "
        "ORDER BY t.transaction_id DESC LIMIT ?"
    )
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def list_all_fees(search: str = "", status: str = "") -> list[dict]:
    """Return college fee records across all students with optional search and status."""
    clauses = ["1 = 1"]
    params: list[object] = []
    status_filter = status.strip().upper()
    if status_filter and status_filter != "ALL":
        clauses.append("f.status = ?")
        params.append(status_filter)
    term = search.strip()
    if term:
        like = f"%{term}%"
        clauses.append(
            "(f.student_id LIKE ? OR s.name LIKE ? OR a.account_number LIKE ? OR f.payment_type LIKE ?)"
        )
        params.extend([like, like, like, like])
    sql = (
        "SELECT f.payment_id, f.student_id, s.name, a.account_number, "
        "f.payment_type, f.amount, f.status, f.due_date, f.paid_at "
        "FROM college_payments f "
        "JOIN students s ON s.student_id = f.student_id "
        "LEFT JOIN accounts a ON a.student_id = f.student_id "
        f"WHERE {' AND '.join(clauses)} "
        "ORDER BY CASE WHEN f.status = 'PENDING' THEN 0 ELSE 1 END, f.payment_id DESC"
    )
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def admin_expense_report(month: str = "", search: str = "") -> dict:
    """Aggregate recorded student expenses across the college."""
    clauses = ["1 = 1"]
    params: list[object] = []
    target_month = month.strip()
    if target_month:
        target_month = _validate_month(target_month)
        clauses.append("substr(e.created_at, 1, 7) = ?")
        params.append(target_month)
    term = search.strip()
    if term:
        like = f"%{term}%"
        clauses.append("(e.student_id LIKE ? OR s.name LIKE ? OR e.category LIKE ? OR e.description LIKE ?)")
        params.extend([like, like, like, like])
    where_sql = " AND ".join(clauses)
    with get_connection() as conn:
        totals = conn.execute(
            f"""SELECT COUNT(*) AS count, COALESCE(SUM(e.amount), 0) AS total
                FROM expenses e
                JOIN students s ON s.student_id = e.student_id
                WHERE {where_sql}""",
            params,
        ).fetchone()
        by_cat = conn.execute(
            f"""SELECT e.category, COUNT(*) AS count, COALESCE(SUM(e.amount), 0) AS total
                FROM expenses e
                JOIN students s ON s.student_id = e.student_id
                WHERE {where_sql}
                GROUP BY e.category
                ORDER BY total DESC, e.category ASC""",
            params,
        ).fetchall()
        records = conn.execute(
            f"""SELECT e.expense_id, e.student_id, s.name, s.course, e.category,
                       e.amount, e.description, e.created_at
                FROM expenses e
                JOIN students s ON s.student_id = e.student_id
                WHERE {where_sql}
                ORDER BY e.expense_id DESC LIMIT 300""",
            params,
        ).fetchall()
    return {
        "month": target_month or "ALL",
        "count": totals["count"],
        "total": totals["total"],
        "by_category": [dict(r) for r in by_cat],
        "records": [dict(r) for r in records],
    }


def admin_statistics() -> dict:
    """Compute real-time admin dashboard metrics directly from SQLite tables."""
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    month = now.strftime("%Y-%m")
    with get_connection() as conn:
        students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        total_accounts = conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
        active = conn.execute("SELECT COUNT(*) FROM accounts WHERE status = 'ACTIVE'").fetchone()[0]
        blocked = conn.execute("SELECT COUNT(*) FROM accounts WHERE status = 'BLOCKED'").fetchone()[0]
        closed = conn.execute("SELECT COUNT(*) FROM accounts WHERE status = 'CLOSED'").fetchone()[0]
        balance = conn.execute("SELECT COALESCE(SUM(balance), 0) FROM accounts").fetchone()[0]
        today_tx = conn.execute(
            "SELECT COUNT(*) FROM transactions WHERE substr(created_at, 1, 10) = ?",
            (today,),
        ).fetchone()[0]
        monthly_tx = conn.execute(
            "SELECT COUNT(*) FROM transactions WHERE substr(created_at, 1, 7) = ?",
            (month,),
        ).fetchone()[0]
        pending_row = conn.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(amount), 0) AS total "
            "FROM college_payments WHERE status = 'PENDING'"
        ).fetchone()
    return {
        "students": students,
        "total_students": students,
        "total_accounts": total_accounts,
        "active_accounts": active,
        "blocked_accounts": blocked,
        "closed_accounts": closed,
        "total_balances": balance,
        "today_transactions": today_tx,
        "monthly_transactions": monthly_tx,
        "pending_fees": pending_row["cnt"],
        "pending_fees_amount": pending_row["total"],
    }


def get_pin_recovery_question(account_number: str) -> str:
    """Return the saved recovery question for an account."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT security_question FROM accounts WHERE account_number = ?",
            (account_number.strip().upper(),),
        ).fetchone()
    if row is None:
        raise ValueError("Account number was not found.")
    question = row["security_question"] if row["security_question"] else ""
    if not question:
        raise ValueError("This account does not have PIN recovery set up.")
    return question


def reset_forgotten_pin(account_number: str, answer: str, new_pin: str) -> None:
    """Reset a PIN after the account's recovery answer is verified."""
    validate_pin(new_pin)
    answer = answer.strip().lower()
    if not answer:
        raise ValueError("Enter the answer to your security question.")

    account_number = account_number.strip().upper()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT pin_salt, pin_hash, security_answer_salt, security_answer_hash, status "
            "FROM accounts WHERE account_number = ?",
            (account_number,),
        ).fetchone()
        if row is None:
            raise ValueError("Account number was not found.")
        if row["status"] != "ACTIVE":
            raise ValueError(f"This account is {row['status'].lower()}.")
        if not row["security_answer_salt"] or not row["security_answer_hash"]:
            raise ValueError("This account does not have PIN recovery set up.")
        if not verify_secret(answer, row["security_answer_salt"], row["security_answer_hash"]):
            raise ValueError("Your security answer is incorrect.")

        pin_salt, pin_hash = hash_secret(new_pin)
        conn.execute(
            "UPDATE accounts SET pin_salt = ?, pin_hash = ? WHERE account_number = ?",
            (pin_salt, pin_hash, account_number),
        )
