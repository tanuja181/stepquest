"""
Login screen — email / password authentication against the local SQLite DB.

Flow
----
1. User fills Email + Password and taps "Sign In".
2. Fields are validated client-side (non-empty).
3. Button is disabled and spinner activates while AuthManager hashes the
   password on a background thread (PBKDF2 ~200 ms).
4a. on_success  → spinner off, navigate to dashboard, start step tracker.
4b. on_error    → spinner off, red error label shown with the exact reason.
"""

from kivy.app import App
from kivy.uix.screenmanager import Screen


class LoginScreen(Screen):

    # ── Button handlers ────────────────────────────────────────────────────────

    def on_email_sign_in(self):
        """Validate locally, then hand off to AuthManager on a worker thread."""
        email = self.ids.email_field.text.strip()
        password = self.ids.password_field.text

        # Fast client-side checks so the user gets instant feedback
        if not email:
            self._show_error("Please enter your email address.")
            return
        if not password:
            self._show_error("Please enter your password.")
            return

        self._set_loading(True)
        self._show_error("")

        App.get_running_app().auth.sign_in(
            email=email,
            password=password,
            on_success=self._on_auth_success,
            on_error=self._on_auth_error,
        )

    def go_to_signup(self):
        self._show_error("")
        self.ids.email_field.text = ""
        self.ids.password_field.text = ""
        self.manager.current = "signup"

    # ── Auth callbacks (always on the Kivy main thread via Clock) ─────────────

    def _on_auth_success(self, user):
        self._set_loading(False)
        self._show_error("")
        App.get_running_app().tracker.start()
        self.manager.current = "dashboard"

    def _on_auth_error(self, error_msg: str):
        self._set_loading(False)
        self._show_error(error_msg)

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _set_loading(self, active: bool):
        self.ids.sign_in_btn.disabled = active
        self.ids.loading.active = active

    def _show_error(self, msg: str):
        self.ids.error_label.text = msg
