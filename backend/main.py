from __future__ import annotations
from fastapi import FastAPI, HTTPException, Security, Depends, Request
from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import subprocess, os
import chrony
import acme
import history
import accesslog
import notify
import notify_api
from config import settings
import auth
import users_api
from auth import require_auth, require_admin, login, logout, change_password, auth_header, public_user

app = FastAPI(
    title="chrony-webui API",
    version="1.0.0",
    description="NTP-Server Monitoring und Konfiguration via chrony",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.include_router(users_api.router)
app.include_router(notify_api.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def _start_history_sampler():
    auth.init()
    history.start()
    notify.start()

@app.middleware("http")
async def _access_log_middleware(request, call_next):
    response = await call_next(request)
    try:
        accesslog.record(
            accesslog.get_client_ip(request),
            request.method, request.url.path, response.status_code,
        )
    except Exception:
        pass
    return response

# Legacy API-Key (Check_MK / externe Tools)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def require_key_or_auth(
    api_key: str = Security(api_key_header),
    token:   str = Security(auth_header),
):
    if api_key and api_key == settings.api_key:
        return
    if token:
        require_auth(token)
        return
    raise HTTPException(status_code=401, detail="Authentifizierung erforderlich")


# ── Auth ──────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str

@app.post("/auth/login", tags=["auth"])
def auth_login(body: LoginRequest, request: Request):
    ip = accesslog.get_client_ip(request)
    try:
        res = login(body.username, body.password)       # {"token": ..., "user": {...}}
    except HTTPException:
        notify.login_failed(body.username, ip)
        raise
    notify.login_ok(body.username, ip)
    return res

@app.post("/auth/logout", tags=["auth"])
def auth_logout(token: str = Security(auth_header), _=Depends(require_auth)):
    logout(token)
    return {"ok": True}

@app.get("/auth/me", tags=["auth"])
def auth_me(user: dict = Depends(require_auth)):
    return {**public_user(user), "authenticated": True}

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password:     str

@app.post("/auth/change-password", tags=["auth"])
def auth_change_password(body: ChangePasswordRequest, user: dict = Depends(require_auth)):
    token = change_password(user, body.current_password, body.new_password)
    notify.emit("security", "password_changed", "info", "Eigenes Passwort geändert", actor=user["username"])
    return {"ok": True, "token": token}      # alle anderen Sitzungen sind beendet, das neue Token gilt weiter


# ── Health (öffentlich) ───────────────────────────────────────────────────────

@app.get("/health", tags=["system"])
def health():
    try:
        tracking = chrony.get_tracking()
        activity = chrony.get_activity()
        stratum  = tracking.get("stratum", 0)
        synced   = stratum > 0 and stratum < 16
        return {
            "status":         "ok" if synced else "warn",
            "synced":         synced,
            "stratum":        stratum,
            "reference":      tracking.get("reference_id", ""),
            "leap_status":    tracking.get("leap_status", ""),
            "online_sources": activity.get("online", 0),
        }
    except Exception as e:
        return {"status": "error", "detail": str(e)}


# ── NTP Status (öffentlich lesbar) ────────────────────────────────────────────

@app.get("/api/status", tags=["ntp"])
def status():
    return {
        "tracking": chrony.get_tracking(),
        "activity": chrony.get_activity(),
        "ntp_clients": len(chrony.get_clients()),
    }

@app.get("/api/sources", tags=["ntp"])
def sources():
    return chrony.get_sources()

@app.get("/api/history", tags=["ntp"])
def api_history(minutes: int | None = None):
    return history.get_history(minutes)

@app.get("/api/clients", tags=["ntp"])
def api_clients(_=Depends(require_auth)):
    return chrony.get_clients()

@app.get("/api/access-log", tags=["ntp"])
def api_access_log(_=Depends(require_auth)):
    return accesslog.get_log()


# ── Konfiguration (Login erforderlich) ────────────────────────────────────────

@app.get("/api/config", tags=["config"])
def get_config(_=Depends(require_auth)):
    return chrony.get_config()

class ServerEntry(BaseModel):
    address: str
    type:    str  = "server"      # server | pool
    prefer:  bool = False
    iburst:  bool = True
    options: str  = ""            # weitere Optionen, z.B. "minpoll 4 maxpoll 8"

class ConfigUpdate(BaseModel):
    # Neu: beliebig viele Server mit je eigenen Optionen. primary/fallback bleiben als
    # Legacy-Eingabe (API-Clients) erhalten, wenn "servers" nicht mitgeschickt wird.
    servers:  list[ServerEntry] | None = None
    primary:  list[str] = []
    fallback: list[str] = []
    allow:    list[str] = []

@app.put("/api/config", tags=["config"])
def update_config(body: ConfigUpdate, me=Depends(require_admin)):
    if body.servers is not None:
        servers = [s.model_dump() for s in body.servers]
    else:
        servers = [{"address": a, "prefer": True,  "iburst": True} for a in body.primary] + \
                  [{"address": a, "prefer": False, "iburst": True} for a in body.fallback]
    if not any(s["address"].strip() for s in servers):
        raise HTTPException(400, "Mindestens ein Server erforderlich")
    try:
        chrony.write_servers(servers, body.allow)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, str(e))
    notify.emit("security", "config_changed", "info", "NTP-Konfiguration geändert",
                "Server: " + ", ".join(s["address"] for s in servers if s["address"].strip())
                + (" | allow: " + ", ".join(a for a in body.allow if a.strip()) if any(a.strip() for a in body.allow) else " | allow: (leer)"),
                actor=me["username"])
    return {"ok": True}


@app.get("/api/chrony-conf", tags=["config"])
def get_raw_conf(_=Depends(require_auth)):
    if chrony.MOCK:
        return {"content": "# Mock-Modus — keine echte chrony.conf\nserver 192.0.2.35 iburst prefer\nserver 192.0.2.36 iburst\nserver 0.pool.ntp.org iburst\n"}
    try:
        with open(settings.chrony_conf_path) as f:
            return {"content": f.read()}
    except FileNotFoundError:
        raise HTTPException(404, f"{settings.chrony_conf_path} nicht gefunden")

class RawConfUpdate(BaseModel):
    content: str

@app.put("/api/chrony-conf", tags=["config"])
def put_raw_conf(body: RawConfUpdate, me=Depends(require_admin)):
    if chrony.MOCK:
        return {"ok": True}
    try:
        with open(settings.chrony_conf_path, "w") as f:
            f.write(body.content)
        subprocess.run(settings.reload_command.split(), check=True, timeout=10)
    except Exception as e:
        raise HTTPException(500, str(e))
    notify.emit("security", "conf_edited", "warning", "chrony.conf manuell geändert", actor=me["username"])
    return {"ok": True}


# ── Zertifikat / ACME (interne step-CA, Login erforderlich) ──────────────────

@app.get("/api/cert/status", tags=["cert"])
def cert_status(_=Depends(require_auth)):
    return acme.get_status()

class CertIssueRequest(BaseModel):
    domain: str
    sans:   list[str] = []
    email:  str | None = None

@app.post("/api/cert/issue", tags=["cert"])
def cert_issue(body: CertIssueRequest, me=Depends(require_admin)):
    if not body.domain.strip():
        raise HTTPException(400, "Domain erforderlich")
    try:
        log = acme.issue_cert(
            body.domain.strip(),
            [s.strip() for s in body.sans if s.strip()],
            body.email.strip() if body.email else None,
        )
    except Exception as e:
        notify.emit("cert", "cert_issue_failed", "critical", "Zertifikat-Anforderung fehlgeschlagen",
                    str(e)[:300], actor=me["username"])
        raise HTTPException(500, str(e))
    notify.emit("security", "cert_issued", "info", f"Zertifikat ausgestellt: {body.domain.strip()}", actor=me["username"])
    return {"ok": True, "log": log}


@app.post("/api/cert/renew", tags=["cert"])
def cert_renew(me=Depends(require_admin)):
    current = acme.get_status()
    domain = current.get("domain")
    if not domain:
        raise HTTPException(400, "Kein Zertifikat vorhanden — zuerst ausstellen")
    try:
        log = acme.renew_cert(domain)
    except Exception as e:
        notify.emit("cert", "cert_renew_failed", "critical", "Zertifikat-Erneuerung fehlgeschlagen",
                    str(e)[:300], actor=me["username"])
        raise HTTPException(500, str(e))
    notify.emit("security", "cert_renewed", "info", f"Zertifikat erneuert: {domain}", actor=me["username"])
    return {"ok": True, "log": log}


# ── Dienste (Login erforderlich) ──────────────────────────────────────────────

@app.post("/api/service/restart", tags=["service"])
def restart_service(me=Depends(require_admin)):
    if chrony.MOCK:
        notify.emit("security", "service_restart", "warning", "chrony neu gestartet (Mock)", actor=me["username"])
        return {"ok": True, "message": "Mock: chrony restart simuliert"}
    try:
        result = subprocess.run(
            settings.restart_command.split(),
            capture_output=True, text=True, timeout=15
        )
        if result.returncode != 0:
            raise HTTPException(500, result.stderr or "Restart fehlgeschlagen")
        notify.emit("security", "service_restart", "warning", "chrony neu gestartet", actor=me["username"])
        return {"ok": True, "message": "chrony neu gestartet"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

@app.get("/api/service/status", tags=["service"])
def service_status(_=Depends(require_auth)):
    if chrony.MOCK:
        return {"active": True, "status": "active (running)", "since": "today"}
    try:
        r = subprocess.run(
            ["systemctl", "is-active", "chrony"],
            capture_output=True, text=True, timeout=5
        )
        active = r.stdout.strip() == "active"
        r2 = subprocess.run(
            ["systemctl", "status", "chrony", "--no-pager", "-l"],
            capture_output=True, text=True, timeout=5
        )
        return {"active": active, "status": r.stdout.strip(), "detail": r2.stdout[:1000]}
    except Exception as e:
        return {"active": False, "status": "error", "detail": str(e)}
