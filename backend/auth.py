"""Authentifizierung: lokale Benutzer (SQLite, scrypt) und optional AD/LDAP.

Ablauf beim Login:
  1. Existiert ein *lokaler* Benutzer mit diesem Namen → Passwort lokal prüfen.
  2. Sonst, wenn LDAP aktiv ist → gegen AD prüfen; bei Erfolg wird der Benutzer (source='ldap') angelegt/aktualisiert.
Rollen: ``admin`` (alles) und ``viewer`` (nur lesen). Bei LDAP-Benutzern setzt die Admin-Gruppe (``ldap_admin_group``)
die Rolle bei jedem Login; ohne Admin-Gruppe bleibt die in der WebUI vergebene Rolle bestehen.
Sitzungen: Token im Speicher, gebunden an ``users.token_version`` – Passwortwechsel/-reset und
„Sitzungen beenden“ machen alle Tokens des Benutzers ungültig.
"""
from __future__ import annotations

import secrets
import time
from typing import Optional

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader

import db
import ldap_auth
from config import settings

auth_header = APIKeyHeader(name="X-Auth-Token", auto_error=False)

_tokens: dict = {}   # token -> {"uid": int, "tv": int, "exp": float}

LDAP_DEFAULTS = {
    "ldap_enabled": "false",
    "ldap_url": "",
    "ldap_domain": "example.com",
    "ldap_base_dn": "DC=corp,DC=example,DC=com",
    "ldap_bind_dn": "",
    "ldap_user_filter": "(sAMAccountName={username})",
    "ldap_tls_verify": "true",
    "ldap_ca_file": "",
    "ldap_nested_groups": "true",
    "ldap_required_group": "",
    "ldap_admin_group": "",
    "ldap_user_group": "",
    "ldap_default_role": "viewer",
}


def init() -> None:
    """DB anlegen und – falls noch kein Benutzer existiert – den Start-Admin aus der Umgebung anlegen."""
    db.init()
    if db.user_count() == 0:
        db.create_user(settings.admin_username, role="admin", source="local",
                       password=settings.admin_password, full_name="Administrator")


def ldap_settings() -> dict:
    cfg = dict(LDAP_DEFAULTS)
    cfg.update(db.get_settings("ldap_"))
    cfg["ldap_bind_password"] = settings.ldap_bind_password
    return cfg


def public_user(u: dict) -> dict:
    return {k: u[k] for k in ("id", "username", "full_name", "email", "role", "source", "active", "created_at", "last_login")}


def _new_session(user: dict) -> str:
    token = secrets.token_hex(32)
    _tokens[token] = {"uid": user["id"], "tv": user["token_version"],
                      "exp": time.time() + settings.session_ttl_hours * 3600}
    return token


def _role(info_role: str) -> str:
    return "admin" if info_role == "admin" else "viewer"


def _ldap_login(username: str, password: str) -> Optional[dict]:
    res, info = ldap_auth.authenticate(username, password, ldap_settings())
    R = ldap_auth.LDAPResult
    if res == R.SUCCESS and info:
        sam = info["username"]
        user = db.get_user_by_name(sam)
        role = _role(info["role"])
        if user is None:
            user = db.create_user(sam, role=role, source="ldap", full_name=info["full_name"], email=info["email"])
        else:
            if user["source"] != "ldap":      # lokaler Benutzer gleichen Namens → nie hierher
                return None
            fields = {"full_name": info["full_name"], "email": info["email"]}
            if info.get("admin_managed"):
                fields["role"] = role
            user = db.update_user(user["id"], **fields)
        return user
    if res == R.UNAVAILABLE:
        raise HTTPException(status_code=503, detail="Anmeldeserver (AD) nicht erreichbar")
    if res == R.NOT_ALLOWED:
        raise HTTPException(status_code=403, detail="Keine Berechtigung (nicht in der erforderlichen AD-Gruppe)")
    return None


def login(username: str, password: str) -> dict:
    username = (username or "").strip()
    user = db.get_user_by_name(username) if username else None
    if user is not None and user["source"] == "local":
        if not (user["active"] and db.verify_password(password, user["password_hash"])):
            raise HTTPException(status_code=401, detail="Ungültige Anmeldedaten")
    else:
        user = _ldap_login(username, password)
        if user is None:
            raise HTTPException(status_code=401, detail="Ungültige Anmeldedaten")
        if not user["active"]:
            raise HTTPException(status_code=403, detail="Benutzer ist deaktiviert")
    db.update_user(user["id"], last_login=time.time())
    return {"token": _new_session(user), "user": public_user(user)}


def logout(token: str) -> None:
    _tokens.pop(token, None)


def revoke_sessions(user_id: int) -> None:
    db.bump_token_version(user_id)
    for t in [t for t, s in _tokens.items() if s["uid"] == user_id]:
        _tokens.pop(t, None)


def change_password(user: dict, current: str, new_pw: str) -> str:
    """Eigenes Passwort ändern (nur lokale Benutzer). Alle Sitzungen enden; zurück kommt ein frisches Token."""
    if user["source"] != "local":
        raise HTTPException(status_code=400, detail="Das Passwort von AD-Benutzern wird im Active Directory geändert")
    if not db.verify_password(current, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Aktuelles Passwort falsch")
    check_password_policy(new_pw)
    db.set_password(user["id"], new_pw)
    revoke_sessions(user["id"])
    return _new_session(db.get_user(user["id"]))


def check_password_policy(pw: str) -> None:
    if len(pw or "") < settings.min_password_len:
        raise HTTPException(status_code=400, detail=f"Passwort muss mindestens {settings.min_password_len} Zeichen haben")


def require_auth(token: Optional[str] = Security(auth_header)) -> dict:
    """Prüft das Token und liefert den aktuellen Benutzer (dict)."""
    if not token:
        raise HTTPException(status_code=401, detail="Nicht angemeldet")
    s = _tokens.get(token)
    if not s:
        raise HTTPException(status_code=401, detail="Ungültiger Token")
    if time.time() > s["exp"]:
        _tokens.pop(token, None)
        raise HTTPException(status_code=401, detail="Session abgelaufen")
    user = db.get_user(s["uid"])
    if user is None or not user["active"] or user["token_version"] != s["tv"]:
        _tokens.pop(token, None)
        raise HTTPException(status_code=401, detail="Sitzung nicht mehr gültig")
    return user


def require_admin(user: dict = Depends(require_auth)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Nur für Administratoren")
    return user
