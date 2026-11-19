"""API für Benachrichtigungen: Einstellungen (Admin ändert, jeder Angemeldete liest), Test, Ereignisse, Status."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import notify
from auth import require_admin, require_auth

router = APIRouter(prefix="/api/notify", tags=["notify"])


class TestRequest(BaseModel):
    channel: str = "both"        # mail | syslog | both


@router.get("/settings")
def get_settings(_=Depends(require_auth)):
    return {**notify.get_config(), "facilities": sorted(notify.FACILITIES, key=notify.FACILITIES.get)}


@router.put("/settings")
def put_settings(body: dict, me=Depends(require_admin)):
    try:
        cfg = notify.save_config(body)
    except ValueError as e:
        raise HTTPException(400, str(e))
    notify.emit("security", "notify_settings_changed", "info", "Benachrichtigungs-Einstellungen geändert",
                actor=me["username"], mail=False)
    return cfg


@router.post("/test")
def test(body: TestRequest, me=Depends(require_admin)):
    if body.channel not in ("mail", "syslog", "both"):
        raise HTTPException(400, "channel muss mail, syslog oder both sein")
    return notify.send_test(body.channel)


@router.get("/events")
def events(_=Depends(require_auth)):
    return notify.get_events()


@router.get("/status")
def status(_=Depends(require_auth)):
    return notify.get_status()
