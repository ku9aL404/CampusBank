"""SQLite setup, connection helpers, and safe backup/restore for CampusBank."""
from contextlib import contextmanager
from datetime import datetime
import os
from pathlib import Path
import sqlite3
import sys


def resolve_default_db_path() -> Path:
    """Resolve DB location: env override, user AppData when packaged, or project dir in dev."""
    override = os.environ.get("CAMPUSBANK_DB_PATH", "").strip()
    if override:
        return Path(override).expanduser()
    if getattr(sys, "frozen", False) or os.environ.get("CAMPUSBANK_USE_APPDATA") == "1":
        if os.name == "nt":
            base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        else:
            base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
        return base / "CampusBank" / "campusbank.db"
    return Path(__file__).with_name("campusbank.db")


DB_PATH = resolve_default_db_path()

REQUIRED_CORE_TABLES = {
    "students",
    "accounts",
    "transactions",
    "expenses",
    "college_payments",
    "admins",
}


@contextmanager
def get_connection():
    """Yield a connection; commit on success, roll back on error, then close."""
    db_file = Path(DB_PATH)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_file, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_database():
    """Create all required tables and indexes if they do not exist."""
    with get_connection() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS students (
                student_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                course TEXT NOT NULL,
                year INTEGER NOT NULL CHECK (year BETWEEN 1 AND 8),
                email TEXT NOT NULL UNIQUE,
                phone TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS accounts (
                account_number TEXT PRIMARY KEY,
                student_id TEXT NOT NULL UNIQUE,
                balance INTEGER NOT NULL DEFAULT 0 CHECK (balance >= 0),
                pin_salt TEXT NOT NULL,
                pin_hash TEXT NOT NULL,
                security_question TEXT NOT NULL DEFAULT '',
                security_answer_salt TEXT NOT NULL DEFAULT '',
                security_answer_hash TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'ACTIVE'
                    CHECK (status IN ('ACTIVE', 'BLOCKED', 'CLOSED')),
                created_at TEXT NOT NULL,
                FOREIGN KEY (student_id) REFERENCES students(student_id)
            );

            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_number TEXT NOT NULL,
                transaction_type TEXT NOT NULL,
                amount INTEGER NOT NULL CHECK (amount > 0),
                balance_after INTEGER NOT NULL CHECK (balance_after >= 0),
                related_account TEXT,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (account_number)
                    REFERENCES accounts(account_number)
            );

            CREATE TABLE IF NOT EXISTS expenses (
                expense_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                category TEXT NOT NULL,
                amount INTEGER NOT NULL CHECK (amount > 0),
                description TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (student_id) REFERENCES students(student_id)
            );

            CREATE TABLE IF NOT EXISTS college_payments (
                payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                payment_type TEXT NOT NULL,
                amount INTEGER NOT NULL CHECK (amount > 0),
                status TEXT NOT NULL DEFAULT 'PENDING'
                    CHECK (status IN ('PENDING', 'PAID')),
                due_date TEXT NOT NULL DEFAULT '',
                paid_at TEXT,
                FOREIGN KEY (student_id) REFERENCES students(student_id)
            );

            CREATE TABLE IF NOT EXISTS admins (
                username TEXT PRIMARY KEY,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS budgets (
                budget_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                month TEXT NOT NULL,
                category TEXT NOT NULL,
                limit_amount INTEGER NOT NULL CHECK (limit_amount > 0),
                updated_at TEXT NOT NULL,
                UNIQUE (student_id, month, category),
                FOREIGN KEY (student_id) REFERENCES students(student_id)
            );

            CREATE TABLE IF NOT EXISTS student_preferences (
                student_id TEXT PRIMARY KEY,
                budget_warning_pct INTEGER NOT NULL DEFAULT 80
                    CHECK (budget_warning_pct BETWEEN 50 AND 95),
                fee_reminder_days INTEGER NOT NULL DEFAULT 7
                    CHECK (fee_reminder_days BETWEEN 1 AND 30),
                low_balance_alert INTEGER NOT NULL DEFAULT 500
                    CHECK (low_balance_alert >= 0),
                updated_at TEXT NOT NULL,
                FOREIGN KEY (student_id) REFERENCES students(student_id)
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_username TEXT NOT NULL,
                action TEXT NOT NULL,
                target_type TEXT NOT NULL DEFAULT '',
                target_id TEXT NOT NULL DEFAULT '',
                details TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_transactions_account_date
                ON transactions(account_number, created_at);
            CREATE INDEX IF NOT EXISTS idx_expenses_student_date
                ON expenses(student_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_fees_student_status
                ON college_payments(student_id, status);
            CREATE INDEX IF NOT EXISTS idx_budgets_student_month
                ON budgets(student_id, month);
            CREATE INDEX IF NOT EXISTS idx_audit_created
                ON audit_logs(created_at);
        """)

        account_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(accounts)").fetchall()
        }
        migrations = {
            "security_question": "ALTER TABLE accounts ADD COLUMN security_question TEXT NOT NULL DEFAULT ''",
            "security_answer_salt": "ALTER TABLE accounts ADD COLUMN security_answer_salt TEXT NOT NULL DEFAULT ''",
            "security_answer_hash": "ALTER TABLE accounts ADD COLUMN security_answer_hash TEXT NOT NULL DEFAULT ''",
        }
        for column, sql in migrations.items():
            if column not in account_columns:
                conn.execute(sql)


def create_backup(destination: str | Path) -> str:
    """Create a consistent SQLite backup of DB_PATH using sqlite3's online backup API."""
    dest = Path(destination).resolve()
    live = Path(DB_PATH).resolve()
    if dest == live:
        raise ValueError("Backup destination cannot overwrite the active database file.")
    if not live.exists():
        raise FileNotFoundError("Active database file does not exist yet.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()

    src_conn = sqlite3.connect(live, timeout=10)
    dst_conn = sqlite3.connect(dest, timeout=10)
    try:
        src_conn.backup(dst_conn)
        check = dst_conn.execute("PRAGMA integrity_check").fetchone()
        if not check or check[0].lower() != "ok":
            raise RuntimeError("Backup verification failed integrity check.")
    except Exception:
        dst_conn.close()
        if dest.exists():
            dest.unlink()
        raise
    finally:
        src_conn.close()
        try:
            dst_conn.close()
        except sqlite3.Error:
            pass
    return str(dest)


def validate_backup(source: str | Path) -> dict:
    """Validate that source is a healthy CampusBank SQLite database and return counts."""
    src = Path(source)
    if not src.exists() or not src.is_file():
        raise ValueError("Selected backup file does not exist.")
    if src.stat().st_size < 100:
        raise ValueError("Selected file is too small to be a valid SQLite backup.")
    with src.open("rb") as handle:
        header = handle.read(16)
    if header != b"SQLite format 3\x00":
        raise ValueError("Selected file is not a valid SQLite database.")

    conn = sqlite3.connect(src, timeout=10)
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()
        if not integrity or integrity[0].lower() != "ok":
            raise ValueError("Backup failed SQLite integrity check.")
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        missing = REQUIRED_CORE_TABLES - tables
        if missing:
            raise ValueError(
                f"Backup is missing required CampusBank tables: {', '.join(sorted(missing))}."
            )
        return {
            "path": str(src.resolve()),
            "students": conn.execute("SELECT COUNT(*) FROM students").fetchone()[0],
            "accounts": conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0],
            "transactions": conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0],
            "college_payments": conn.execute("SELECT COUNT(*) FROM college_payments").fetchone()[0],
            "expenses": conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0],
        }
    except sqlite3.DatabaseError as exc:
        raise ValueError(f"Backup file could not be read as a SQLite database: {exc}") from exc
    finally:
        conn.close()


def restore_backup(source: str | Path) -> dict:
    """Validate source backup, create a pre-restore safety snapshot, and restore safely."""
    summary = validate_backup(source)
    src = Path(source).resolve()
    live = Path(DB_PATH).resolve()
    if src == live:
        raise ValueError("Cannot restore the active database onto itself.")

    safety_path = ""
    if live.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = live.parent / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        safety_path = create_backup(backup_dir / f"pre_restore_{stamp}.db")

    src_conn = sqlite3.connect(src, timeout=10)
    dst_conn = sqlite3.connect(live, timeout=10)
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        src_conn.close()
        dst_conn.close()

    # Ensure newer tables/indexes exist even when restoring an older Phase 1 backup
    initialize_database()
    summary["safety_backup"] = safety_path
    return summary
