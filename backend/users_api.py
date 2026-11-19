"""Benutzerverwaltung + LDAP-Einstellungen (nur Administratoren)."""
from __future__ import annotations

import re
import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import auth
import db
import ldap_auth
import notify
from auth import require_admin

router = APIRouter(tags=["users"])

_NAME_RE = re.compile(r"^[A-Za-z0-9._\-@]{1,64}$")


class UserCreate(BaseModel):
    username: str
    password: str
    role: str = "viewer"
    full_name: str = ""
    email: str = ""


class UserUpdate(BaseModel):
    role: Optional[str] = None
    active: Optional[bool] = None
    full_name: Optional[str] = None
    email: Optional[str] = None


class PasswordReset(BaseModel):
    new_password: str


class LdapTest(BaseModel):
    username: str = ""
    password: str = ""


def _get(user_id: int) -> dict:
    u = db.get_user(user_id)
    if not u:
        raise HTTPException(404, "Benutzer nicht gefunden")
    return u


def _check_role(role: str) -> None:
    if role not in db.ROLES:
        raise HTTPException(400, "Rolle muss 'admin' oder 'viewer' sein")


def _last_admin_guard(user: dict, new_role: str, new_active: bool) -> None:
    """Der letzte aktive Administrator darf weder herabgestuft noch deaktiviert/gelöscht werden."""
    if user["role"] == "admin" and user["active"] and (new_role != "admin" or not new_active):
        if db.count_active_admins(exclude_id=user["id"]) == 0:
            raise HTTPException(400, "Der letzte aktive Administrator kann nicht geändert werden")


@router.get("/api/users")
def list_users(_=Depends(require_admin)):
    return [auth.public_user(u) for u in db.list_users()]


@router.post("/api/users")
def create_user(body: UserCreate, me=Depends(require_admin)):
    name = body.username.strip()
    if not _NAME_RE.match(name):
        raise HTTPException(400, "Benutzername: 1–64 Zeichen (Buchstaben, Ziffern, . _ - @)")
    _check_role(body.role)
    auth.check_password_policy(body.password)
    try:
        u = db.create_user(name, role=body.role, source="local", password=body.password,
                           full_name=body.full_name.strip(), email=body.email.strip())
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Benutzername existiert bereits")
    notify.emit("security", "user_created", "info", f"Benutzer angelegt: {name}", f"Rolle {body.role}", actor=me["username"])
    return auth.public_user(u)


@router.put("/api/users/{user_id}")
def update_user(user_id: int, body: UserUpdate, me=Depends(require_admin)):
    u = _get(user_id)
    role = body.role if body.role is not None else u["role"]
    active = body.active if body.active is not None else u["active"]
    _check_role(role)
    _last_admin_guard(u, role, active)
    fields = {"role": role, "active": active}
    if body.full_name is not None:
        fields["full_name"] = body.full_name.strip()
    if body.email is not None:
        fields["email"] = body.email.strip()
    updated = db.update_user(user_id, **fields)
    if not active or role != u["role"]:
        auth.revoke_sessions(user_id)       # neue Rechte gelten sofort
    notify.emit("security", "user_changed", "info", f"Benutzer geändert: {u['username']}",
                f"Rolle {u['role']} -> {role}, aktiv {u['active']} -> {active}", actor=me["username"])
    return auth.public_user(updated)


@router.post("/api/users/{user_id}/reset-password")
def reset_password(user_id: int, body: PasswordReset, me=Depends(require_admin)):
    u = _get(user_id)
    if u["source"] != "local":
        raise HTTPException(400, "AD-Benutzer haben kein lokales Passwort")
    auth.check_password_policy(body.new_password)
    db.set_password(user_id, body.new_password)
    auth.revoke_sessions(user_id)
    notify.emit("security", "password_reset", "warning", f"Passwort zurückgesetzt: {u['username']}", actor=me["username"])
    return {"ok": True}


@router.post("/api/users/{user_id}/revoke-sessions")
def revoke(user_id: int, _=Depends(require_admin)):
    _get(user_id)
    auth.revoke_sessions(user_id)
    return {"ok": True}


@router.delete("/api/users/{user_id}")
def delete_user(user_id: int, me=Depends(require_admin)):
    u = _get(user_id)
    if u["id"] == me["id"]:
        raise HTTPException(400, "Das eigene Konto kann nicht gelöscht werden")
    _last_admin_guard(u, "viewer", False)
    auth.revoke_sessions(user_id)
    db.delete_user(user_id)
    notify.emit("security", "user_deleted", "warning", f"Benutzer gelöscht: {u['username']}", actor=me["username"])
    return {"ok": True}


# ── LDAP ──────────────────────────────────────────────────────────────────────

def _public_ldap() -> dict:
    cfg = auth.ldap_settings()
    out = {k: cfg[k] for k in auth.LDAP_DEFAULTS}
    out["has_bind_password"] = bool(cfg.get("ldap_bind_password"))
    out["ldap3_installed"] = ldap_auth._HAS_LDAP3
    return out


@router.get("/api/ldap/settings")
def get_ldap(_=Depends(require_admin)):
    return _public_ldap()


@router.put("/api/ldap/settings")
def put_ldap(body: dict, me=Depends(require_admin)):
    values = {}
    for k, v in body.items():
        if k in auth.LDAP_DEFAULTS:
            values[k] = ("true" if v else "false") if isinstance(v, bool) else str(v).strip()
    if values.get("ldap_default_role", "viewer") not in db.ROLES:
        raise HTTPException(400, "ldap_default_role muss 'admin' oder 'viewer' sein")
    db.put_settings(values)
    notify.emit("security", "ldap_changed", "warning", "AD/LDAP-Einstellungen geändert",
                "aktiviert" if str(values.get("ldap_enabled", "")).lower() == "true" else "", actor=me["username"])
    return _public_ldap()


@router.post("/api/ldap/test")
def test_ldap(body: LdapTest, _=Depends(require_admin)):
    """Schrittweiser Verbindungstest (mit Benutzername+Passwort auch der komplette Login ohne Anlage eines Benutzers)."""
    return ldap_auth.diagnose(auth.ldap_settings(), body.username, body.password)
