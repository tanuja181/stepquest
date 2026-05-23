"""
StepQuest — Cross-Platform Step Tracking & Rewards App
Entry point: boots KivyMD, wires shared services, hands off to ScreenManager.

Run locally (desktop/simulator):
    pip install -r requirements.txt
    python main.py

Build for Android:
    buildozer android debug deploy run

Build for iOS (macOS only):
    toolchain build kivy
    toolchain create StepQuest .
    open StepQuest-ios/StepQuest.xcodeproj
"""

import os

# ── Kivy must be configured before any kivy imports ───────────────────────────
os.environ.setdefault("KIVY_NO_CONSOLELOG", "0")

from kivy.lang import Builder
from kivy.uix.screenmanager import ScreenManager, FadeTransition
from kivy.core.window import Window
from kivymd.app import MDApp

from core.database import Database
from core.auth import AuthManager
from core.tracker import StepTracker
from core.rewards import RewardsEngine

# Screens are imported here so Kivy registers their KV rules before the
# ScreenManager tries to instantiate them.
from screens.login_screen import LoginScreen       # noqa: F401
from screens.signup_screen import SignupScreen     # noqa: F401
from screens.dashboard_screen import DashboardScreen  # noqa: F401
from screens.rewards_screen import RewardsScreen   # noqa: F401

# Widget must be imported before its KV rule is loaded
from widgets.circular_progress import CircularProgress  # noqa: F401

# Desktop preview dimensions (ignored on real devices — full display is used)
Window.size = (390, 844)


class StepQuestApp(MDApp):
    """
    Root application class. Owns the singleton services shared by all screens.

    Service initialisation order
    ----------------------------
    1. Database  — must exist before AuthManager so the schema is ready.
    2. AuthManager(db) — receives the DB instance; no global state needed.
    3. StepTracker, RewardsEngine — independent of auth.

    Screens access services via ``App.get_running_app()``:
        app = App.get_running_app()
        app.auth.sign_in(...)
        app.tracker.steps
        app.rewards.available_points
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # 1. Open / create the SQLite database (~/.stepquest.db)
        self.db = Database()
        # 2. Auth manager — inject the DB so it never uses global state
        self.auth = AuthManager(self.db)
        # 3. Remaining services
        self.tracker = StepTracker()
        self.rewards = RewardsEngine()

    def build(self):
        # ── Theme ──────────────────────────────────────────────────────────────
        self.theme_cls.primary_palette = "Teal"
        self.theme_cls.accent_palette = "Amber"
        self.theme_cls.theme_style = "Light"
        self.title = "StepQuest"

        # ── Load KV layout files ───────────────────────────────────────────────
        kv_dir = os.path.join(os.path.dirname(__file__), "ui")
        for kv_file in ("login.kv", "signup.kv", "dashboard.kv", "rewards.kv"):
            Builder.load_file(os.path.join(kv_dir, kv_file))

        # ── Build screen graph ─────────────────────────────────────────────────
        sm = ScreenManager(transition=FadeTransition(duration=0.25))
        sm.add_widget(LoginScreen(name="login"))
        sm.add_widget(SignupScreen(name="signup"))
        sm.add_widget(DashboardScreen(name="dashboard"))
        sm.add_widget(RewardsScreen(name="rewards"))
        return sm

    def on_start(self):
        """Restore a previous session so returning users skip the login screen."""
        if self.auth.restore_session():
            self.root.current = "dashboard"
            self.tracker.start()

    def on_stop(self):
        """Release sensor resources before the process exits."""
        self.tracker.stop()


if __name__ == "__main__":
    StepQuestApp().run()
