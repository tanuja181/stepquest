"""
Dashboard screen — the primary post-login view.

Displays:
  • Personalised greeting (first name or email prefix)
  • Logged-in user's email address (subtitle)
  • Animated circular step-progress ring (CircularProgress widget)
  • Live step count and daily-goal label
  • Quest Points balance
  • Streak counter (stub — ready for server-side streak logic)
  • CTA button to the Rewards Store
"""

from kivy.app import App
from kivy.uix.screenmanager import Screen
from kivy.animation import Animation


class DashboardScreen(Screen):

    def on_enter(self):
        """
        Bind to StepTracker.steps every time this screen becomes active.
        Unbinding on on_leave prevents stale callbacks when off-screen.
        """
        app = App.get_running_app()
        self._refresh(app)
        app.tracker.bind(steps=self._on_steps_changed)

    def on_leave(self):
        App.get_running_app().tracker.unbind(steps=self._on_steps_changed)

    def go_to_rewards(self):
        self.manager.current = "rewards"

    def sign_out(self):
        app = App.get_running_app()
        app.tracker.stop()
        app.auth.sign_out()
        self.manager.current = "login"

    # ── Private ────────────────────────────────────────────────────────────────

    def _on_steps_changed(self, tracker, new_steps: int):
        """Kivy property callback — always fires on the main thread."""
        app = App.get_running_app()
        app.rewards.sync_from_steps(new_steps)
        self._refresh(app)

    def _refresh(self, app):
        steps = app.tracker.steps
        goal = app.tracker.daily_goal
        points = app.rewards.available_points

        self.ids.step_label.text = f"{steps:,}"
        self.ids.goal_label.text = f"/ {goal:,} steps"
        self.ids.points_label.text = f"{points:,} QP"

        # Animate the progress ring to the new fraction (smooth, 0.5 s ease)
        target_angle = app.tracker.progress_fraction * 360
        Animation(
            angle=target_angle, duration=0.5, t="out_quad"
        ).start(self.ids.progress_arc)

        # ── Greeting — prefer display_name, fall back to email prefix ──────────
        user = app.auth.current_user
        if user:
            if user.display_name:
                first = user.display_name.split()[0]
            else:
                # Use the part of the email before the @ as a friendly name
                first = user.email.split("@")[0]
            self.ids.greeting_label.text = f"Hey, {first}! 👋"
            # Show the full email below the greeting
            self.ids.user_email_label.text = user.email
        else:
            self.ids.greeting_label.text = "Hey there! 👋"
            self.ids.user_email_label.text = ""
