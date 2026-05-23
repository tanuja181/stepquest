"""
SQLite database manager for StepQuest.

Schema
------
  users    — accounts: email, password hash+salt, steps, reward points
  sessions — remember-me tokens (one active token per user)

Usage
-----
    from core.database import Database

    db = Database()                          # opens/creates once at app start
    uid = db.create_user(email, pw_hash, salt, display_name)
    row = db.get_user_by_email(email)        # dict or None
    db.update_steps(uid, 8_500)
"""

import sqlite3
import os
from contextlib import contextmanager
from datetime import datetime, timezone

# ── Storage path ───────────────────────────────────────────────────────────────
# Home directory so the file survives app restarts on every platform.
DB_PATH = os.path.join(os.path.expanduser("~"), ".stepquest.db")

# ── DDL — executed once at startup (idempotent) ────────────────────────────────
_DDL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT    UNIQUE NOT NULL,
    password_hash TEXT    NOT NULL,
    salt          TEXT    NOT NULL,
    display_name  TEXT    NOT NULL DEFAULT '',
    created_at    TEXT    NOT NULL,
    total_steps   INTEGER NOT NULL DEFAULT 0,
    reward_points INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sessions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    token      TEXT    UNIQUE NOT NULL,
    created_at TEXT    NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
"""


class Database:
    """
    Lightweight wrapper around sqlite3.

    One instance lives for the entire application lifetime (created in
    StepQuestApp.__init__ and passed to AuthManager).

    Every public method opens a connection, executes its query, commits,
    and closes — never leaking a handle. The private ``_conn`` context
    manager handles that automatically and rolls back on any error.
    """

    def __init__(self, path: str = DB_PATH):
        self.path = path
        self._initialize()

    # ── Internal ───────────────────────────────────────────────────────────────

    def _initialize(self):
        """Create tables if they do not exist yet (safe to call every launch)."""
        with self._conn() as conn:
            conn.executescript(_DDL)

    @contextmanager
    def _conn(self):
        """
        Yields an open sqlite3 connection configured with:
          • row_factory = sqlite3.Row   → rows behave like read-only dicts
          • foreign_keys = ON           → cascade deletes work
        Commits on clean exit; rolls back and re-raises on any exception.
        """
        conn = sqlite3.connect(self.path)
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

    # ── Users ──────────────────────────────────────────────────────────────────

    def create_user(
        self,
        email: str,
        password_hash: str,
        salt: str,
        display_name: str = "",
    ) -> int:
        """
        Insert a new user row.

        Raises
        ------
        sqlite3.IntegrityError
            If the email already exists (UNIQUE constraint).

        Returns
        -------
        int
            The auto-assigned primary-key id of the new user.
        """
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO users
                    (email, password_hash, salt, display_name, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (email.lower().strip(), password_hash, salt, display_name, now),
            )
            return cur.lastrowid

    def get_user_by_email(self, email: str) -> "dict | None":
        """Return the full user row as a plain dict, or None if not found."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE email = ?",
                (email.lower().strip(),),
            ).fetchone()
        return dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> "dict | None":
        """Return the full user row as a plain dict, or None if not found."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return dict(row) if row else None

    def update_steps(self, user_id: int, total_steps: int):
        """
        Persist the step count and recalculate reward_points.
        Conversion rate: 100 steps = 1 Quest Point (mirrors RewardsEngine).
        """
        points = total_steps // 100
        with self._conn() as conn:
            conn.execute(
                "UPDATE users SET total_steps = ?, reward_points = ? WHERE id = ?",
                (total_steps, points, user_id),
            )

    # ── Sessions ───────────────────────────────────────────────────────────────

    def save_session(self, user_id: int, token: str):
        """
        Upsert: delete any existing session for this user, then insert a new one.
        Enforces one active session per user — old devices are logged out.
        """
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE user_id = ?",
                (user_id,),
            )
            conn.execute(
                "INSERT INTO sessions (user_id, token, created_at) VALUES (?, ?, ?)",
                (user_id, token, now),
            )

    def get_session(self, token: str) -> "dict | None":
        """Return the session row for the given token, or None."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE token = ?",
                (token,),
            ).fetchone()
        return dict(row) if row else None

    def delete_session(self, token: str):
        with self._conn() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE token = ?",
                (token,),
            )

    def delete_sessions_for_user(self, user_id: int):
        """Remove all sessions for a user (called on sign-out)."""
        with self._conn() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE user_id = ?",
                (user_id,),
            )
