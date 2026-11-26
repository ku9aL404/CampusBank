"""Start CampusBank."""
import sys

from database import DB_PATH, initialize_database
from gui import CampusBankApp


def main() -> int:
    initialize_database()
    app = CampusBankApp()
    if "--smoke-check" in sys.argv:
        app.withdraw()
        app.update_idletasks()
        app.destroy()
        print(f"SMOKE_OK DB_PATH={DB_PATH}")
        return 0
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
