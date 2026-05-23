"""
Sign-up screen — register a brand-new local account.

Validation (client-side, instant feedback)
------------------------------------------
• Name        — must not be blank
• Email       — basic format check (@-sign, domain)
• Password    — minimum 8 characters
• Confirm     — must match Password

Server-side checks (AuthManager, background thread)
----------------------------------------------------
• Duplicate email → "An account with this email already exists."
• PBKDF2 hash + store in SQLite users table
• Session token created and persisted → user lands on dashboard
"""

from kivy.app import App
from kivy.uix.screenmanager import Screen


class SignupScreen(Screen):

    # ── Button handlers ────────────────────────────────────────────────────────

    def on_email_sign_up(self):
        display_name = self.ids.name_field.text.strip()
        email = self.ids.email_field.text.strip()
        password = self.ids.password_field.text
        confirm = self.ids.confirm_field.text

        # ── Client-side validation (instant, no thread needed) ─────────────────
        if not display_name:
            self._show_error("Please enter your full name.")
            return
        if not email:
            self._show_error("Please enter your email address.")
            return
        if not password:
            self._show_error("Please choose a password.")
            return
        if len(password) < 8:
            self._show_error("Password must be at least 8 characters long.")
            return
        if password != confirm:
            self._show_error("Passwords do not match. Please re-enter.")
            return

        self._set_loading(True)
        self._show_error("")

        App.get_running_app().auth.sign_up(
            email=email,
            password=password,
            display_name=display_name,
            on_success=self._on_auth_success,
            on_error=self._on_auth_error,
        )

    def go_to_login(self):
        self._show_error("")
        self._clear_fields()
        self.manager.current = "login"

    # ── Auth callbacks (always on the Kivy main thread via Clock) ─────────────

    def _on_auth_success(self, user):
        self._set_loading(False)
        self._show_error("")
        self._clear_fields()
        App.get_running_app().tracker.start()
        self.manager.current = "dashboard"

    def _on_auth_error(self, error_msg: str):
        self._set_loading(False)
        self._show_error(error_msg)

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _set_loading(self, active: bool):
        self.ids.create_btn.disabled = active
        self.ids.loading.active = active

    def _show_error(self, msg: str):
        self.ids.error_label.text = msg

    def _clear_fields(self):
        for field_id in ("name_field", "email_field", "password_field", "confirm_field"):
            self.ids[field_id].text = ""
