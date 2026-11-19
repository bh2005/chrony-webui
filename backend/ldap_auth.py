"""Optional LDAP / Active Directory authentication.

Requires: ldap3 (pip install ldap3)
If ldap3 is not installed, all calls return (LDAPResult.DISABLED, None).

Non-sensitive settings (url, base_dn, filters, groups, TLS) come from the DB app_settings
table so admins can change them without touching the server.
The bind password is read from the environment (CHRONYWEBUI_LDAP_BIND_PASSWORD).

Two modes:
  * Service account (``ldap_bind_dn`` set): search the user, then bind as the found DN.
  * UPN bind (``ldap_domain`` set, no bind DN): bind directly as ``user@domain``, then read the own entry.
  * Neither set: legacy behaviour (anonymous search), kept for existing installations.

``ldap_url`` may list several servers (separated by space, comma or semicolon); they are tried in order when a
server is not reachable (wrong credentials never trigger a failover).
TLS: for ``ldaps://`` the server certificate is verified (``ldap_tls_verify``, default true) against
``ldap_ca_file`` or the system CA bundle.
Groups: values that look like a DN (contain ``=``) match the exact DN and - if ``ldap_nested_groups`` is on -
nested membership via the AD matching rule 1.2.840.113556.1.4.1941; plain text keeps the old behaviour
(case-insensitive substring of a ``memberOf`` entry).
"""

from __future__ import annotations

import logging
import os
import re
import ssl
from enum import Enum

log = logging.getLogger(__name__)

try:
    from ldap3 import Connection, Server, Tls
    from ldap3.core.exceptions import LDAPException
    from ldap3.utils.conv import escape_filter_chars

    _HAS_LDAP3 = True
except ImportError:
    _HAS_LDAP3 = False

NESTED_RULE = "1.2.840.113556.1.4.1941"
_SYSTEM_CA_BUNDLE = "/etc/ssl/certs/ca-certificates.crt"
_USER_RE = re.compile(r"^[A-Za-z0-9._\-@ ]{1,64}$")
_ATTRS = ["displayName", "mail", "memberOf", "userAccountControl", "distinguishedName"]


class LDAPResult(str, Enum):
    SUCCESS = "success"
    WRONG_PASSWORD = "wrong_password"
    NOT_ALLOWED = "not_allowed"  # authenticated, but not member of the required group
    NOT_FOUND = "not_found"
    UNAVAILABLE = "unavailable"
    DISABLED = "disabled"


def _flag(settings: dict, key: str, default: bool) -> bool:
    v = str(settings.get(key, "")).strip().lower()
    if not v:
        return default
    return v in ("1", "true", "yes", "on")


def _urls(settings: dict) -> list:
    return [u for u in re.split(r"[\s,;]+", settings.get("ldap_url", "").strip()) if u]


def _base_dn(settings: dict) -> str:
    base = settings.get("ldap_base_dn", "").strip()
    if base:
        return base
    dom = settings.get("ldap_domain", "").strip()
    return ",".join(f"DC={p}" for p in dom.split(".")) if dom else ""


def _tls(settings: dict, url: str):
    if not url.lower().startswith("ldaps"):
        return None
    if not _flag(settings, "ldap_tls_verify", True):
        return Tls(validate=ssl.CERT_NONE)
    ca = settings.get("ldap_ca_file", "").strip()
    if not ca and os.path.exists(_SYSTEM_CA_BUNDLE):
        ca = _SYSTEM_CA_BUNDLE
    return Tls(validate=ssl.CERT_REQUIRED, ca_certs_file=ca or None)


def _open(url: str, user: str, password: str, settings: dict):
    """Connect and bind. Returns ``(connection, kind, detail)``; ``kind`` is None on success, ``"invalid"`` for wrong
    credentials and ``"unavailable"`` for connection/TLS problems. (Replaced in tests.)"""
    from ldap3.core.exceptions import LDAPBindError, LDAPSocketOpenError

    try:
        server = Server(url, tls=_tls(settings, url), connect_timeout=5)
        conn = Connection(server, user=user, password=password, raise_exceptions=True, receive_timeout=10)
        conn.bind()
        return conn, None, ""
    except LDAPBindError as exc:
        return None, "invalid", str(exc)
    except (LDAPSocketOpenError, LDAPException, OSError) as exc:
        return None, "unavailable", f"{type(exc).__name__}: {exc}"


def _connect_any(settings: dict, user: str, password: str, steps=None, label="Bind"):
    """Try each configured server in order; only connectivity problems move on to the next one."""
    last = ("unavailable", "kein Server konfiguriert")
    for url in _urls(settings):
        conn, kind, detail = _open(url, user, password, settings)
        if conn:
            _step(steps, f"{label} ({url})", True)
            return conn, url, None, ""
        _step(steps, f"{label} ({url})", False, detail)
        last = (kind, detail)
        if kind == "invalid":
            break
    return None, "", last[0], last[1]


def _step(steps, name: str, ok: bool, detail: str = "") -> None:
    if steps is not None:
        steps.append({"step": name, "ok": ok, "detail": detail})


def _is_member(conn, base_dn: str, user_dn: str, member_of: list, group: str, nested: bool) -> bool:
    group = (group or "").strip()
    if not group:
        return False
    low = [m.lower() for m in member_of]
    if "=" not in group:  # legacy: free text, substring of a memberOf entry
        return any(group.lower() in m for m in low)
    if group.lower() in low:
        return True
    if nested:
        flt = f"(&(distinguishedName={escape_filter_chars(user_dn)})(memberOf:{NESTED_RULE}:={escape_filter_chars(group)}))"
        conn.search(base_dn, flt, attributes=["distinguishedName"], size_limit=1)
        return bool(conn.entries)
    return False


def _find_user(conn, base_dn: str, settings: dict, username: str):
    flt = settings.get("ldap_user_filter", "(sAMAccountName={username})").strip() or "(sAMAccountName={username})"
    flt = flt.format(username=escape_filter_chars(username.split("@")[0]))
    conn.search(base_dn, flt, attributes=_ATTRS, size_limit=2)
    return conn.entries[0] if len(conn.entries) == 1 else None, flt, len(conn.entries)


def _attr(entry, name: str):
    try:
        v = getattr(entry, name)
        return v.value
    except Exception:
        return None


def _str_list(entry, name: str) -> list:
    v = _attr(entry, name)
    if v is None:
        return []
    return [str(v)] if isinstance(v, str) else [str(x) for x in v]


def _int(entry, name: str) -> int:
    try:
        return int(_attr(entry, name) or 0)
    except (TypeError, ValueError):
        return 0


def _map_role(admin: bool, member_user: bool, settings: dict) -> str:
    default = settings.get("ldap_default_role", "viewer").strip()
    if admin:
        return "admin"
    if member_user:
        return "user"
    return default if default in ("admin", "user", "viewer") else "viewer"


def _run(username: str, password: str, settings: dict, steps=None):
    """Core: returns (LDAPResult, user_dict | None)."""
    if not _HAS_LDAP3:
        _step(steps, "Konfiguration", False, "ldap3 ist nicht installiert")
        return LDAPResult.DISABLED, None
    if not _flag(settings, "ldap_enabled", False) or not _urls(settings):
        _step(steps, "Konfiguration", False, "LDAP ist nicht aktiviert oder keine Server-URL gesetzt")
        return LDAPResult.DISABLED, None
    username = (username or "").strip()
    if not username or not password:
        _step(steps, "Eingabe", False, "Benutzername und Passwort erforderlich")
        return LDAPResult.DISABLED, None
    if not _USER_RE.match(username):
        _step(steps, "Eingabe", False, "Benutzername enthält unzulässige Zeichen")
        return LDAPResult.NOT_FOUND, None

    bind_dn = settings.get("ldap_bind_dn", "").strip()
    domain = settings.get("ldap_domain", "").strip()
    base_dn = _base_dn(settings)
    nested = _flag(settings, "ldap_nested_groups", True)
    sam = username.split("@")[0]

    if bind_dn or not domain:  # mode A (and legacy anonymous search)
        conn, url, kind, detail = _connect_any(settings, bind_dn, settings.get("ldap_bind_password", ""), steps, "Service-Account-Bind")
        if not conn:
            if kind == "invalid":
                log.warning("ldap: service account bind rejected: %s", detail)
            return LDAPResult.UNAVAILABLE, None
        entry, flt, n = _find_user(conn, base_dn, settings, username)
        if not entry:
            conn.unbind()
            _step(steps, "Benutzer suchen", False, f"{n} Treffer für {flt} (erwartet: 1)")
            return LDAPResult.NOT_FOUND, None
        user_dn = str(entry.entry_dn)
        _step(steps, "Benutzer suchen", True, user_dn)
        if _int(entry, "userAccountControl") & 0x2:  # ACCOUNTDISABLE
            conn.unbind()
            _step(steps, "Konto", False, "Konto ist im AD deaktiviert")
            return LDAPResult.WRONG_PASSWORD, None
        user_conn, kind, detail = _open(url, user_dn, password, settings)
        if not user_conn:
            conn.unbind()
            _step(steps, "Passwort prüfen", False, detail)
            return (LDAPResult.WRONG_PASSWORD if kind == "invalid" else LDAPResult.UNAVAILABLE), None
        user_conn.unbind()
        _step(steps, "Passwort prüfen", True)
    else:  # mode B: UPN bind
        upn = username if "@" in username else f"{username}@{domain}"
        conn, url, kind, detail = _connect_any(settings, upn, password, steps, f"Bind als {upn}")
        if not conn:
            return (LDAPResult.WRONG_PASSWORD if kind == "invalid" else LDAPResult.UNAVAILABLE), None
        entry, flt, n = _find_user(conn, base_dn, settings, username)
        if not entry:
            conn.unbind()
            _step(steps, "Benutzer suchen", False, f"{n} Treffer für {flt} (erwartet: 1)")
            return LDAPResult.NOT_FOUND, None
        user_dn = str(entry.entry_dn)
        _step(steps, "Benutzer suchen", True, user_dn)

    try:
        member_of = _str_list(entry, "memberOf")
        required = settings.get("ldap_required_group", "").strip()
        if required:
            ok = _is_member(conn, base_dn, user_dn, member_of, required, nested)
            _step(steps, "Pflichtgruppe", ok, required)
            if not ok:
                log.warning("ldap: %s is not a member of the required group", username)
                return LDAPResult.NOT_ALLOWED, None
        admin_group = settings.get("ldap_admin_group", "").strip()
        user_group = settings.get("ldap_user_group", "").strip()
        admin = _is_member(conn, base_dn, user_dn, member_of, admin_group, nested)
        member_user = _is_member(conn, base_dn, user_dn, member_of, user_group, nested)
        if admin_group:
            _step(steps, "Admin-Gruppe", True, "Mitglied: " + ("ja" if admin else "nein"))
        if user_group:
            _step(steps, "User-Gruppe", True, "Mitglied: " + ("ja" if member_user else "nein"))
        return LDAPResult.SUCCESS, {
            "username": sam,
            "full_name": str(_attr(entry, "displayName") or sam),
            "email": str(_attr(entry, "mail") or ""),
            "role": _map_role(admin, member_user, settings),
            "admin_managed": bool(admin_group),
        }
    finally:
        conn.unbind()


def authenticate(username: str, password: str, settings: dict) -> tuple["LDAPResult", dict | None]:
    """Authenticate username/password against LDAP.

    Returns:
      (SUCCESS, user_dict)         — authenticated; user_dict has username/full_name/email/role/admin_managed
      (WRONG_PASSWORD, None)       — user found, password wrong or account disabled
      (NOT_ALLOWED, None)          — authenticated, but not in the required group
      (NOT_FOUND, None)            — user not found in the directory
      (UNAVAILABLE, None)          — no server reachable / service account rejected
      (DISABLED, None)             — LDAP is not enabled / ldap3 missing / empty input
    """
    try:
        return _run(username, password, settings)
    except Exception as exc:  # defensive: a broken LDAP must never break the login page
        log.warning("ldap: unexpected error for user=%s: %s", username, exc)
        return LDAPResult.UNAVAILABLE, None


def diagnose(settings: dict, username: str = "", password: str = "") -> dict:
    """Step-by-step connection test for the settings page. Without credentials only the service-account bind is tried."""
    steps: list = []
    if username and password:
        res, info = _run(username, password, settings, steps)
        return {"ok": res == LDAPResult.SUCCESS, "result": res.value, "steps": steps, "user": info}
    if not _HAS_LDAP3 or not _flag(settings, "ldap_enabled", False) or not _urls(settings):
        _step(steps, "Konfiguration", False, "LDAP ist nicht aktiviert oder keine Server-URL gesetzt (ldap_enabled, ldap_url)")
    elif settings.get("ldap_bind_dn", "").strip():
        conn, _url, _kind, _detail = _connect_any(settings, settings["ldap_bind_dn"].strip(), settings.get("ldap_bind_password", ""), steps, "Service-Account-Bind")
        if conn:
            conn.unbind()
    elif settings.get("ldap_domain", "").strip():
        _step(steps, "Konfiguration", True, "UPN-Bind: zum Testen Benutzername und Passwort eingeben")
    else:
        _step(steps, "Konfiguration", False, "Weder Service-Account (ldap_bind_dn) noch Domain (ldap_domain) gesetzt – nur anonyme Suche")
    return {"ok": bool(steps) and all(s["ok"] for s in steps), "result": "", "steps": steps, "user": None}
