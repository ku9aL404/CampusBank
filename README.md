# CampusBank - Student Banking & College Financial Management System

A Python desktop application built with **Tkinter**, **SQLite**, and the Python standard library.

## Features
- **Student Portal (7-section dashboard)**:
  - `Overview`: Available balance, quick banking shortcuts, monthly spending breakdown, fee reminders (`OVERDUE` / `DUE SOON`), budget warnings, and recent transactions.
  - `My Account`: Student profile, account number copy, and editable contact information (`Email` & `Phone`).
  - `Banking`: Deposit, withdrawal, peer transfer simulation with confirmation dialogs, searchable/sortable transaction history, scoped transaction receipts, and CSV export.
  - `Campus Services`: College fee tracking with urgency reminders and simulated fee payments.
  - `Expenses`: Category expense logging, monthly category summary, and Monthly Budget Planner with warning thresholds.
  - `Statements`: Monthly statement reconciliation (`Opening`, `Deposits`, `Withdrawals`, `Closing`) with CSV and printable multi-page PDF export.
  - `Settings`: Salted PBKDF2-HMAC-SHA256 PIN change and configurable alert/budget preferences.
- **Admin Portal (7-section dashboard)**:
  - `Overview`: 7 real-time SQLite KPI cards (`Total Students`, `Total Accounts`, `Active Accounts`, `Blocked Accounts`, `Monthly Transactions`, `Pending College Fees`, `Total Account Balance`).
  - `Students & Accounts`: Searchable/sortable student management and account activation/blocking/closing.
  - `Transactions`: Campus-wide searchable/filterable transaction monitor with CSV export.
  - `College Fees`: Assign new fees and edit pending fees.
  - `Expense Reports`: Cross-student spending analytics and CSV export.
  - `Audit Logs`: Persistent timestamped trail of administrative actions.
  - `Settings`: WAL-safe SQLite database backup creation, integrity/schema validation, and restore with automatic pre-restore safety snapshots.

## Requirements (Running From Source)
- Python 3.10 or newer (tested with Python 3.12.10)
- Tkinter included in your Python installation
- No external runtime pip packages required (`pyinstaller` is only needed to build the Windows `.exe`)

## Run From Source
1. Verify Python & Tkinter:
   ```powershell
   python --version
   python -m tkinter
   ```
2. Run the automated test suite (uses a temporary SQLite database):
   ```powershell
   python -m unittest test_banking.py -v
   ```
3. Launch the application:
   ```powershell
   python main.py
   ```
4. On first launch, open the **First Admin** tab to create an administrator account, then register test students.

## Windows Desktop Distribution
See [WINDOWS_INSTALL.md](WINDOWS_INSTALL.md) for instructions on running `dist\CampusBank\CampusBank.exe`, `%LOCALAPPDATA%\CampusBank\campusbank.db` persistence across updates, and rebuilding with `.\build_windows.ps1`.

## Important Limitation
This is an educational simulator, not production banking software. Do not enter real banking credentials or real personal/financial data. Deposits and fees are simulated, and no real money or external bank connections exist.
