"""SQLite-Speicher für Benutzer und App-Einstellungen (nur Standardbibliothek).

Tabellen:
  users(id, username, full_name, email, role, source, password_hash, active,
        token_version, created_at, last_login)
  app_settings(key, value)   -- z. B. ldap_* (siehe ldap_auth.py)

Passwörter lokaler Benutzer: scrypt (hashlib), Format ``scrypt$<n>$<r>$<p>$<salt-hex>$<hash-hex>``.
"""
from __future__ import annotations

import contextlib
import hashlib
import hmac
import os
import secrets
import sqlite3
import threading
import time
from typing import Optional

from config import settings

_lock = threading.RLock()
_SCRYPT = (2 ** 14, 8, 1)

ROLES = ("admin", "viewer")


def _path() -> str:
    return os.path.join(settings.data_dir, "app.db")


@contextlib.contextmanager
def _conn():
    """Verbindung mit Commit/Rollback und garantiertem Schließen (``with sqlite3.connect()`` schließt nicht)."""
    os.makedirs(settings.data_dir, exist_ok=True)
    c = sqlite3.connect(_path(), timeout=10)
    c.row_factory = sqlite3.Row
    try:
        with c:
            yield c
    finally:
        c.close()


def init() -> None:
    with _lock, _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
                full_name     TEXT NOT NULL DEFAULT '',
                email         TEXT NOT NULL DEFAULT '',
                role          TEXT NOT NULL DEFAULT 'viewer',
                source        TEXT NOT NULL DEFAULT 'local',
                password_hash TEXT NOT NULL DEFAULT '',
                active        INTEGER NOT NULL DEFAULT 1,
                token_version INTEGER NOT NULL DEFAULT 0,
                created_at    REAL NOT NULL,
                last_login    REAL
            )"""
        )
        c.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    try:
        os.chmod(_path(), 0o600)
    except OSError:
        pass


# ── Passwörter ────────────────────────────────────────────────────────────────

def hash_password(password: str) -> str:
    n, r, p = _SCRYPT
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=32)
    return f"scrypt${n}${r}${p}${salt.hex()}${h.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, h = stored.split("$")
        if scheme != "scrypt":
            return False
        calc = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(calc.hex(), h)
    except Exception:
        return False


# ── Benutzer ──────────────────────────────────────────────────────────────────

def _public(row: Optional[sqlite3.Row]) -> Optional[dict]:
    if row is None:
        return None
    d = dict(row)
    d["active"] = bool(d["active"])
    return d


def get_user(user_id: int) -> Optional[dict]:
    with _lock, _conn() as c:
        return _public(c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())


def get_user_by_name(username: str) -> Optional[dict]:
    with _lock, _conn() as c:
        return _public(c.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone())


def list_users() -> list:
    with _lock, _conn() as c:
        return [_public(r) for r in c.execute("SELECT * FROM users ORDER BY username COLLATE NOCASE")]


def count_active_admins(exclude_id: Optional[int] = None) -> int:
    with _lock, _conn() as c:
        q = "SELECT COUNT(*) FROM users WHERE role='admin' AND active=1"
        args: tuple = ()
        if exclude_id is not None:
            q += " AND id<>?"
            args = (exclude_id,)
        return c.execute(q, args).fetchone()[0]


def create_user(username: str, role: str = "viewer", source: str = "local", password: str = "",
                full_name: str = "", email: str = "") -> dict:
    ph = hash_password(password) if password else ""
    with _lock, _conn() as c:
        cur = c.execute(
            "INSERT INTO users(username, full_name, email, role, source, password_hash, created_at) VALUES (?,?,?,?,?,?,?)",
            (username, full_name, email, role, source, ph, time.time()),
        )
        return _public(c.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone())


def update_user(user_id: int, **fields) -> Optional[dict]:
    allowed = {"full_name", "email", "role", "active", "last_login"}
    sets = {k: v for k, v in fields.items() if k in allowed}
    if sets:
        if "active" in sets:
            sets["active"] = 1 if sets["active"] else 0
        cols = ", ".join(f"{k}=?" for k in sets)
        with _lock, _conn() as c:
            c.execute(f"UPDATE users SET {cols} WHERE id=?", (*sets.values(), user_id))
    return get_user(user_id)


def set_password(user_id: int, password: str) -> None:
    """Setzt das Passwort und beendet alle Sitzungen des Benutzers (token_version + 1)."""
    with _lock, _conn() as c:
        c.execute("UPDATE users SET password_hash=?, token_version=token_version+1 WHERE id=?",
                  (hash_password(password), user_id))


def bump_token_version(user_id: int) -> None:
    with _lock, _conn() as c:
        c.execute("UPDATE users SET token_version=token_version+1 WHERE id=?", (user_id,))


def delete_user(user_id: int) -> None:
    with _lock, _conn() as c:
        c.execute("DELETE FROM users WHERE id=?", (user_id,))


def user_count() -> int:
    with _lock, _conn() as c:
        return c.execute("SELECT COUNT(*) FROM users").fetchone()[0]


# ── Einstellungen ─────────────────────────────────────────────────────────────

def get_settings(prefix: str = "") -> dict:
    with _lock, _conn() as c:
        rows = c.execute("SELECT key, value FROM app_settings WHERE key LIKE ?", (prefix + "%",)).fetchall()
    return {r["key"]: r["value"] for r in rows}


def put_settings(values: dict) -> None:
    with _lock, _conn() as c:
        for k, v in values.items():
            c.execute("INSERT INTO app_settings(key, value) VALUES (?,?) "
                      "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, str(v)))
