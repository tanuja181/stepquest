"""
Security layer — password hashing and session-token management.

Password hashing
----------------
PBKDF2-HMAC-SHA256 with a unique random 32-byte salt per password.
Iteration count: 260 000 (OWASP 2023 minimum for PBKDF2-SHA256).
Both the derived key and the salt are hex-encoded before storage so
they are safe in any SQLite TEXT column and never contain null bytes.

Session tokens
--------------
A 64-char hex string (256 bits of entropy) is generated with
``secrets.token_hex`` after every successful login or registration.
It is written to a local JSON file (~/.stepquest_session.json) AND
inserted into the ``sessions`` table.  On next launch:
  1. The file is read to get the token.
  2. The DB is queried with that token to confirm it is still valid.
  3. If valid, the matching user row is loaded → app skips to dashboard.
This two-factor check means deleting the DB or the file alone is enough
to force a fresh login, and the token cannot be forged without DB access.
"""

import binascii
import hashlib
import hmac
import json
import os
import secrets

# ── Constants ──────────────────────────────────────────────────────────────────
_PBKDF2_ITERATIONS = 260_000   # OWASP 2023 minimum for PBKDF2-SHA256
_SALT_BYTES = 32               # 256-bit salt
_SESSION_FILE = os.path.join(os.path.expanduser("~"), ".stepquest_session.json")


# ── Password hashing ──────────────────────────────────────────────────────────

def hash_password(plaintext: str) -> tuple:
    """
    Derive a secure hash from a plaintext password.

    Returns
    -------
    (hex_hash, hex_salt) : tuple[str, str]
        Store BOTH columns in the ``users`` table.
        Never store the plaintext.

    Example
    -------
        pw_hash, salt = hash_password("hunter2")
        db.create_user(email, pw_hash, salt, name)
    """
    salt_bytes = os.urandom(_SALT_BYTES)
    key = hashlib.pbkdf2_hmac(
        "sha256",
        plaintext.encode("utf-8"),
        salt_bytes,
        _PBKDF2_ITERATIONS,
    )
    return (
        binascii.hexlify(key).decode(),
        binascii.hexlify(salt_bytes).decode(),
    )


def verify_password(plaintext: str, stored_hash: str, stored_salt: str) -> bool:
    """
    Verify a plaintext password against a stored (hash, salt) pair.

    Uses ``hmac.compare_digest`` for constant-time comparison to prevent
    timing-based side-channel attacks.
    """
    salt_bytes = binascii.unhexlify(stored_salt)
    key = hashlib.pbkdf2_hmac(
        "sha256",
        plaintext.encode("utf-8"),
        salt_bytes,
        _PBKDF2_ITERATIONS,
    )
    computed = binascii.hexlify(key).decode()
    return hmac.compare_digest(computed, stored_hash)


# ── Token generation ──────────────────────────────────────────────────────────

def generate_token() -> str:
    """Return a cryptographically random 64-char hex string (256-bit entropy)."""
    return secrets.token_hex(32)


# ── Session file I/O ──────────────────────────────────────────────────────────

def save_session_file(user_id: int, token: str):
    """
    Write {user_id, token} to the local session file.
    Called after every successful sign-in or sign-up.
    """
    with open(_SESSION_FILE, "w") as fh:
        json.dump({"user_id": user_id, "token": token}, fh)


def load_session_file() -> "dict | None":
    """
    Read and validate the local session file.

    Returns
    -------
    dict with keys ``user_id`` (int) and ``token`` (str), or None if
    the file is missing, malformed, or uses the old Firebase format.
    """
    if not os.path.exists(_SESSION_FILE):
        return None
    try:
        with open(_SESSION_FILE) as fh:
            data = json.load(fh)
        # Require exactly the keys written by save_session_file.
        # Old Firebase-format files (uid, email, id_token …) will fail
        # this check and return None — the user is asked to log in again.
        if isinstance(data.get("user_id"), int) and isinstance(data.get("token"), str):
            return data
    except (json.JSONDecodeError, TypeError, AttributeError):
        pass
    return None


def clear_session_file():
    """Delete the local session file (called on sign-out)."""
    if os.path.exists(_SESSION_FILE):
        os.remove(_SESSION_FILE)
