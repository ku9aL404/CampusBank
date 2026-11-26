"""Tkinter application shell for CampusBank. Routes Auth, Student, and Admin views."""
import tkinter as tk

from ui_admin import AdminDashboardView
from ui_auth import AuthPortal
from ui_student import StudentDashboardView
from ui_theme import BG, configure_styles


class CampusBankApp(tk.Tk):
    """Single-window modern fintech shell for CampusBank."""

    def __init__(self):
        super().__init__()
        self.title("CampusBank | Student Banking & College Finance")
        self.geometry("1180x740")
        self.minsize(920, 620)
        self.configure(bg=BG)
        configure_styles(self)
        self._active_view: tk.Widget | None = None
        self.show_home()

    def _mount(self, view: tk.Widget) -> None:
        if self._active_view is not None and self._active_view.winfo_exists():
            self._active_view.destroy()
        self._active_view = view
        self._active_view.pack(fill="both", expand=True)

    def show_home(self) -> None:
        """Show the authentication and registration portal."""
        portal = AuthPortal(
            self,
            on_student_login=self.open_student_dashboard,
            on_admin_login=self.open_admin_dashboard,
        )
        self._mount(portal)

    def open_student_dashboard(self, student: dict) -> None:
        """Open the 7-section student dashboard in the main window."""
        view = StudentDashboardView(self, student=student, on_logout=self.show_home)
        self._mount(view)

    def open_admin_dashboard(self, username: str) -> None:
        """Open the 7-section administrator dashboard in the main window."""
        view = AdminDashboardView(self, username=username, on_logout=self.show_home)
        self._mount(view)
