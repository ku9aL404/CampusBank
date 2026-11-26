# CampusBank — Windows Installation & Usage Guide

CampusBank is a local educational Student Banking and College Financial Management desktop application built with Python, Tkinter, and SQLite.

---

## 1. Installing & Running the Packaged Windows App (One-Folder Distribution)

No Python installation is required to run the packaged Windows distribution.

1. Locate or extract the **`CampusBank`** distribution folder (generated at `dist\CampusBank\`):
   - `CampusBank.exe`
   - `_internal\` (bundled Python 3.12 runtime, Tkinter/Tcl/Tk libraries, and application modules)
2. Copy the entire `CampusBank` folder to a convenient location on your Windows PC, such as:
   - `C:\Users\<YourName>\Apps\CampusBank\` (recommended — no administrator elevation required)
   - Do **not** run `CampusBank.exe` directly from inside a `.zip` archive without extracting first.
   - Keep `CampusBank.exe` and the `_internal` folder together in the same directory.
3. Double-click **`CampusBank.exe`** to launch CampusBank.
   - If Windows SmartScreen warns about an unrecognized app (normal for unsigned local builds), click **More info → Run anyway**.

---

## 2. Where Your Data Is Stored (And Why It Survives Updates)

When running the packaged Windows executable (`CampusBank.exe`):

- **Database file**: `%LOCALAPPDATA%\CampusBank\campusbank.db`  
  (for example: `C:\Users\YourName\AppData\Local\CampusBank\campusbank.db`)
- **Why this matters**: No database file is bundled inside the `CampusBank` program folder. When you replace `CampusBank` with a newer version or move the application folder, your student accounts, balances, transaction history, expenses, budgets, college fees, and audit logs remain preserved in `%LOCALAPPDATA%\CampusBank\`.
- **Custom database location (optional)**: Set the `CAMPUSBANK_DB_PATH` environment variable before launching `CampusBank.exe` if you want to point to a specific `.db` file.
- **Note for source runs**: Running `python main.py` from the source folder creates/reads `campusbank.db` beside `main.py` unless `CAMPUSBANK_DB_PATH` or `CAMPUSBANK_USE_APPDATA=1` is set.

---

## 3. First-Time Setup & Basic Usage

1. **Create First Administrator**:
   - On first launch (when no admin exists), open the **First Admin** tab.
   - Create an admin username (≥ 3 characters) and password (≥ 10 characters).
2. **Register Students**:
   - Open **Register Student**, fill in Student ID, Name, Course, Year, Email, Phone, a 4–8 digit PIN, and optional opening deposit.
   - Save the generated Account Number (`CBXXXXXXXX`) shown upon registration.
3. **Student Portal**:
   - Sign in with your Account Number and PIN.
   - Use the sidebar (`Overview`, `My Account`, `Banking`, `Campus Services`, `Expenses`, `Statements`, `Settings`) to check balances, deposit/withdraw/transfer, view receipts, manage monthly budgets, pay simulated college fees, and export CSV or printable PDF statements.
4. **Admin Portal**:
   - Sign in via **Admin Login**.
   - Monitor live college metrics, search and activate/block/close accounts, assign or edit college fees, review expense reports and audit logs, and create/restore validated SQLite backups under **Settings**.

---

## 4. Backups & Updating to a New Version

Before upgrading `CampusBank` to a newer build:

1. Open **Admin Portal → Settings → Database Backup & Restore → Create Backup...** and save a verified `.db` snapshot to a safe folder (e.g., `Documents\CampusBankBackups\`).
2. Delete or replace the old `CampusBank` application folder with the new `CampusBank` folder.
3. Launch the new `CampusBank.exe` — it will automatically connect to `%LOCALAPPDATA%\CampusBank\campusbank.db` and preserve all existing records.

---

## 5. Rebuilding the Windows Executable From Source (Developers)

Requirements: Python 3.10+ (tested on Python 3.12.10) with Tkinter and `pyinstaller`.

```powershell
# 1. Run the automated test suite
python -m unittest test_banking.py -v

# 2. Build the one-folder Windows distribution
.\build_windows.ps1
```

The output folder is created at `dist\CampusBank\`.

---

## 6. Troubleshooting

- **"Tkinter / _internal missing" error on launch**: Make sure the entire `CampusBank` folder (including `_internal\`) was extracted/copied together, not just `CampusBank.exe`.
- **Database appears empty when switching between `python main.py` and `CampusBank.exe`**: Source runs store `campusbank.db` in the source folder by default, whereas `CampusBank.exe` stores it in `%LOCALAPPDATA%\CampusBank\campusbank.db`. You can import your source `.db` into the packaged app via **Admin → Settings → Validate & Restore Backup...**.
- **Educational limitation**: CampusBank is a local educational banking simulator. Do not enter real bank PINs, passwords, or real financial data.
