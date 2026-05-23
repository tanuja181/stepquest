"""
Local Authentication Manager

Replaces the original Firebase/Google OAuth stub with a fully-offline
SQLite + PBKDF2 flow.  No network connection or cloud deployment required.

Public API (unchanged from the old Firebase version so no KV bindings break)
-----------------------------------------------------------------------------
    auth = AuthManager(db)
    auth.sign_up(email, password, display_name, on_success, on_error)
    auth.sign_in(email, password, on_success, on_error)
    auth.sign_out()
    auth.restore_session()  → bool
    auth.add_auth_listener(callback)

Threading model
---------------
sign_up / sign_in run PBKDF2 in a daemon thread (hashing 260 k iterations
takes ~200–300 ms on an M-series chip — long enough to need a spinner).
on_success / on_error are always delivered back on the Kivy main thread via
``Clock.schedule_once`` so UI updates are safe with no extra locking.
"""

import re
import sqlite3
import threading

from core import auth_backend as _backend
from core.database import Database

# ── Validation ────────────────────────────────────────────────────────────────
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MIN_PASSWORD_LEN = 8


class AuthError(Exception):
    """Raised with a user-visible message on any auth failure."""


# ── Value object ──────────────────────────────────────────────────────────────

class User:
    """
    Represents an authenticated user.

    Attributes
    ----------
    uid          : int   — primary key in the users table
    email        : str   — normalised (lower-cased) email address
    display_name : str   — human-readable name (may be empty)
    id_token     : str   — session token (kept for API compatibility)
    total_steps  : int   — persisted step count from the DB
    reward_points: int   — persisted QP from the DB
    """

    def __init__(
        self,
        uid: int,
        email: str,
        display_name: str,
        id_token: str,
        total_steps: int = 0,
        reward_points: int = 0,
    ):
        self.uid = uid
        self.email = email
        self.display_name = display_name
        self.id_token = id_token
        self.total_steps = total_steps
        self.reward_points = reward_points

    @classmethod
    def from_db_row(cls, row: dict, token: str = "") -> "User":
        return cls(
            uid=row["id"],
            email=row["email"],
            display_name=row.get("display_name", ""),
            id_token=token,
            total_steps=row.get("total_steps", 0),
            reward_points=row.get("reward_points", 0),
        )

    def __repr__(self) -> str:
        return f"<User id={self.uid} email={self.email!r}>"


# ── Manager ───────────────────────────────────────────────────────────────────

class AuthManager:
    """
    Manages sign-in state, session persistence, and auth-state listeners.

    Parameters
    ----------
    db : Database
        The shared Database instance created in StepQuestApp.__init__.
    """

    def __init__(self, db: Database):
        self._db = db
        self.current_user: "User | None" = None
        self._listeners: list = []

    # ── Public API ─────────────────────────────────────────────────────────────

    def sign_up(
        self,
        email: str,
        password: str,
        display_name: str,
        on_success,
        on_error,
    ):
        """
        Register a new account and immediately sign in.
        Runs PBKDF2 in a daemon thread; callbacks fire on the Kivy main thread.
        """
        threading.Thread(
            target=self._do_sign_up,
            args=(email, password, display_name, on_success, on_error),
            daemon=True,
        ).start()

    def sign_in(self, email: str, password: str, on_success, on_error):
        """
        Authenticate against the local DB.
        Runs PBKDF2 in a daemon thread; callbacks fire on the Kivy main thread.
        """
        threading.Thread(
            target=self._do_sign_in,
            args=(email, password, on_success, on_error),
            daemon=True,
        ).start()

    def sign_out(self):
        """Clear the current session from DB and disk, reset state."""
        if self.current_user:
            self._db.delete_sessions_for_user(self.current_user.uid)
        _backend.clear_session_file()
        self.current_user = None
        self._notify_listeners(None)

    def restore_session(self) -> bool:
        """
        Attempt to restore a previous login session.

        Reads the local session file, validates the token against the DB,
        and loads the matching user row.  Returns True on success so
        StepQuestApp.on_start can skip straight to the dashboard.
        """
        session = _backend.load_session_file()
        if not session:
            return False

        # Double-check: token must exist in DB (guards against stale files)
        db_session = self._db.get_session(session["token"])
        if not db_session:
            _backend.clear_session_file()
            return False

        user_row = self._db.get_user_by_id(session["user_id"])
        if not user_row:
            _backend.clear_session_file()
            return False

        self.current_user = User.from_db_row(user_row, session["token"])
        self._notify_listeners(self.current_user)
        return True

    def add_auth_listener(self, callback):
        """Register callback(User | None) fired on every auth-state change."""
        self._listeners.append(callback)

    # ── Private — worker threads ───────────────────────────────────────────────

    def _do_sign_up(self, email, password, display_name, on_success, on_error):
        from kivy.clock import Clock

        def _success(dt):
            on_success(user)

        def _error(dt):
            on_error(msg)

        try:
            # ── Validate inputs ────────────────────────────────────────────────
            self._validate_email(email)
            self._validate_password(password)
            if display_name and len(display_name.strip()) == 0:
                raise AuthError("Please enter your name.")

            # ── Hash & store ───────────────────────────────────────────────────
            pw_hash, salt = _backend.hash_password(password)
            try:
                user_id = self._db.create_user(
                    email, pw_hash, salt, display_name.strip()
                )
            except sqlite3.IntegrityError:
                raise AuthError(
                    "An account with this email already exists. "
                    "Please sign in instead."
                )

            # ── Create session ─────────────────────────────────────────────────
            token = _backend.generate_token()
            self._db.save_session(user_id, token)
            _backend.save_session_file(user_id, token)

            # ── Build User object ──────────────────────────────────────────────
            user_row = self._db.get_user_by_id(user_id)
            user = User.from_db_row(user_row, token)
            self.current_user = user
            self._notify_listeners(user)
            Clock.schedule_once(_success, 0)

        except AuthError as exc:
            msg = str(exc)
            Clock.schedule_once(_error, 0)
        except Exception as exc:
            msg = f"Unexpected error: {exc}"
            Clock.schedule_once(_error, 0)

    def _do_sign_in(self, email, password, on_success, on_error):
        from kivy.clock import Clock

        def _success(dt):
            on_success(user)

        def _error(dt):
            on_error(msg)

        try:
            # ── Look up user ───────────────────────────────────────────────────
            user_row = self._db.get_user_by_email(email)
            if not user_row:
                raise AuthError(
                    "No account found for this email. "
                    "Please check for typos or create an account."
                )

            # ── Verify password (constant-time) ────────────────────────────────
            if not _backend.verify_password(
                password,
                user_row["password_hash"],
                user_row["salt"],
            ):
                raise AuthError("Incorrect password. Please try again.")

            # ── Create / refresh session ───────────────────────────────────────
            token = _backend.generate_token()
            self._db.save_session(user_row["id"], token)
            _backend.save_session_file(user_row["id"], token)

            # ── Build User object ──────────────────────────────────────────────
            user = User.from_db_row(user_row, token)
            self.current_user = user
            self._notify_listeners(user)
            Clock.schedule_once(_success, 0)

        except AuthError as exc:
            msg = str(exc)
            Clock.schedule_once(_error, 0)
        except Exception as exc:
            msg = f"Unexpected error: {exc}"
            Clock.schedule_once(_error, 0)

    # ── Private — validation ───────────────────────────────────────────────────

    @staticmethod
    def _validate_email(email: str):
        if not _EMAIL_RE.match(email.strip()):
            raise AuthError("Please enter a valid email address (e.g. you@example.com).")

    @staticmethod
    def _validate_password(password: str):
        if len(password) < _MIN_PASSWORD_LEN:
            raise AuthError(
                f"Password must be at least {_MIN_PASSWORD_LEN} characters long."
            )

    def _notify_listeners(self, user: "User | None"):
        for cb in self._listeners:
            try:
                cb(user)
            except Exception:
                pass  # never let a listener crash the auth flow
