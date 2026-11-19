"""Benachrichtigungen: Ereignisse erfassen und per Mail und/oder Syslog weitermelden.

Zwei Arten von Ereignissen
  * Zustände (Monitor-Schleife, alle CHECK_INTERVAL s): NTP synchron, Zeitquellen erreichbar,
    chrony-Dienst aktiv, Zertifikat-Restlaufzeit. Ein Problem wird erst nach der Karenzzeit
    gemeldet (kein Alarm bei kurzem Flackern), bei Verschlechterung erneut, bei Besserung als
    „Wieder in Ordnung" und optional als Erinnerung, solange es besteht.
  * Einzelereignisse (emit): Logins, Konfigurations-/Benutzeränderungen, Neustarts usw.

Kanäle: SMTP (Mail-Gateway, optional STARTTLS) und Syslog (RFC 5424, UDP oder TCP). Alle Einstellungen
liegen in der SQLite-DB (app_settings, Präfix ``notify_``) und gelten ohne Neustart. Der Versand läuft in
einem Hintergrund-Pool, damit ein langsamer Mail-Server keinen Request blockiert.
Die Ereignisliste (letzte 200) liegt nur im Speicher und ist nach einem Neustart leer.
"""
from __future__ import annotations

import asyncio
import re
import smtplib
import socket
import ssl
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.message import EmailMessage

import acme
import chrony
import db

CHECK_INTERVAL = 30          # Sekunden zwischen den Zustandsprüfungen
CERT_CHECK_EVERY = 600       # Zertifikat nur alle 10 min prüfen (openssl-Aufruf)
MAX_EVENTS = 200
BRUTE_WINDOW = 600           # Login-Fehlversuche je IP in diesem Fenster (s) ...
BRUTE_LIMIT = 5              # ... ab dieser Anzahl geht eine Mail raus

GROUPS = ("sync", "service", "cert", "security")
SEVERITY_NUM = {"critical": 2, "warning": 4, "info": 6}          # Syslog-Severity
SEVERITY_LABEL = {"critical": "KRITISCH", "warning": "WARNUNG", "info": "INFO"}
_RANK = {"info": 0, "warning": 1, "critical": 2}
FACILITIES = {"kern": 0, "user": 1, "daemon": 3, "auth": 4, "syslog": 5, "authpriv": 10,
              **{f"local{i}": 16 + i for i in range(8)}}

DEFAULTS = {
    "mail_enabled": "false", "mail_host": "", "mail_port": "25", "mail_from": "", "mail_to": "",
    "mail_starttls": "false",
    "syslog_enabled": "false", "syslog_host": "", "syslog_port": "514", "syslog_proto": "udp",
    "syslog_facility": "local0", "syslog_tag": "chrony-webui",
    "ev_sync": "true", "ev_service": "true", "ev_cert": "true", "ev_security": "true",
    "cert_warn_days": "30", "cert_crit_days": "7", "grace_minutes": "3", "repeat_hours": "24",
    "recovery": "true",
}
_BOOLS = ("mail_enabled", "mail_starttls", "syslog_enabled", "ev_sync", "ev_service", "ev_cert",
          "ev_security", "recovery")
_INTS = {"mail_port": (1, 65535), "syslog_port": (1, 65535), "cert_warn_days": (1, 365),
         "cert_crit_days": (1, 365), "grace_minutes": (0, 1440), "repeat_hours": (0, 720)}

_HOST_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.:\-]*[A-Za-z0-9])?$")
_MAIL_RE = re.compile(r"^[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[^@\s,;<>\"]+$")
_TAG_RE = re.compile(r"^[A-Za-z0-9_.\-]{1,32}$")

_lock = threading.RLock()
_events: deque = deque(maxlen=MAX_EVENTS)
_states: dict[str, dict] = {}
_fail_log: dict[str, deque] = {}
_last_cert_check = 0.0
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="notify")
HOST = socket.gethostname()


def _submit(fn, *args) -> None:
    """Versand im Hintergrund; Tests ersetzen das durch einen direkten Aufruf."""
    _pool.submit(fn, *args)


# ── Einstellungen ─────────────────────────────────────────────────────────────

def get_config() -> dict:
    raw = dict(DEFAULTS)
    raw.update({k[len("notify_"):]: v for k, v in db.get_settings("notify_").items()})
    cfg: dict = {}
    for k, v in raw.items():
        if k in _BOOLS:
            cfg[k] = str(v).lower() == "true"
        elif k in _INTS:
            try:
                cfg[k] = int(v)
            except ValueError:
                cfg[k] = int(DEFAULTS[k])
        elif k == "mail_to":
            cfg[k] = [a.strip() for a in re.split(r"[,;\s]+", v) if a.strip()]
        else:
            cfg[k] = v
    return cfg


def validate(body: dict) -> dict:
    """Prüft die Einstellungen und liefert die zu speichernden String-Werte; ValueError mit lesbarer Meldung."""
    cur = get_config()
    cfg = {**cur, **{k: v for k, v in body.items() if k in DEFAULTS}}
    out: dict[str, str] = {}
    for k in _BOOLS:
        out[k] = "true" if bool(cfg[k]) else "false"
    for k, (lo, hi) in _INTS.items():
        try:
            n = int(cfg[k])
        except (TypeError, ValueError):
            raise ValueError(f"{k}: Zahl erwartet")
        if not lo <= n <= hi:
            raise ValueError(f"{k}: Wert muss zwischen {lo} und {hi} liegen")
        out[k] = str(n)
    if int(out["cert_crit_days"]) > int(out["cert_warn_days"]):
        raise ValueError("Zertifikat: die kritische Schwelle darf nicht größer sein als die Warn-Schwelle")

    for k in ("mail_host", "syslog_host"):
        v = str(cfg[k] or "").strip()
        if v and not _HOST_RE.match(v):
            raise ValueError(f"{k}: ungültiger Hostname oder IP")
        out[k] = v
    recipients = cfg["mail_to"] if isinstance(cfg["mail_to"], list) else re.split(r"[,;\s]+", str(cfg["mail_to"] or ""))
    recipients = [a.strip() for a in recipients if a.strip()]
    if len(recipients) > 10:
        raise ValueError("Höchstens 10 Empfänger")
    for a in recipients:
        if not _MAIL_RE.match(a):
            raise ValueError(f"Ungültige E-Mail-Adresse: {a}")
    out["mail_to"] = ", ".join(recipients)
    sender = str(cfg["mail_from"] or "").strip()
    if sender and not _MAIL_RE.match(sender):
        raise ValueError(f"Ungültige Absenderadresse: {sender}")
    out["mail_from"] = sender
    if str(cfg["syslog_proto"]).lower() not in ("udp", "tcp"):
        raise ValueError("Syslog-Protokoll muss udp oder tcp sein")
    out["syslog_proto"] = str(cfg["syslog_proto"]).lower()
    if cfg["syslog_facility"] not in FACILITIES:
        raise ValueError("Unbekannte Syslog-Facility")
    out["syslog_facility"] = cfg["syslog_facility"]
    tag = str(cfg["syslog_tag"] or "").strip()
    if not _TAG_RE.match(tag):
        raise ValueError("Syslog-Tag: 1–32 Zeichen (Buchstaben, Ziffern, . _ -)")
    out["syslog_tag"] = tag

    if out["mail_enabled"] == "true" and not (out["mail_host"] and out["mail_from"] and recipients):
        raise ValueError("Mail aktivieren: Server, Absender und mindestens ein Empfänger sind nötig")
    if out["syslog_enabled"] == "true" and not out["syslog_host"]:
        raise ValueError("Syslog aktivieren: Server ist nötig")
    return out


def save_config(body: dict) -> dict:
    values = validate(body)
    db.put_settings({f"notify_{k}": v for k, v in values.items()})
    return get_config()


# ── Versand ───────────────────────────────────────────────────────────────────

def _one_line(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip()


def send_syslog(cfg: dict, severity: str, message: str) -> None:
    pri = FACILITIES[cfg["syslog_facility"]] * 8 + SEVERITY_NUM[severity]
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    line = f"<{pri}>1 {ts} {HOST} {cfg['syslog_tag']} - - - {_one_line(message)}"
    data = line.encode("utf-8", "replace")
    addr = (cfg["syslog_host"], cfg["syslog_port"])
    if cfg["syslog_proto"] == "tcp":
        with socket.create_connection(addr, timeout=5) as s:
            s.sendall(data + b"\n")
    else:
        infos = socket.getaddrinfo(addr[0], addr[1], type=socket.SOCK_DGRAM)
        family, _, _, _, sockaddr = infos[0]
        with socket.socket(family, socket.SOCK_DGRAM) as s:
            s.settimeout(5)
            s.sendto(data[:1400], sockaddr)


def send_mail(cfg: dict, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = _one_line(subject)
    msg["From"] = cfg["mail_from"]
    msg["To"] = ", ".join(cfg["mail_to"])
    msg.set_content(body)
    with smtplib.SMTP(cfg["mail_host"], cfg["mail_port"], timeout=15) as s:
        if cfg["mail_starttls"]:
            s.starttls(context=ssl.create_default_context())
        s.send_message(msg)


def _mail_body(e: dict) -> str:
    when = datetime.fromtimestamp(e["ts"]).strftime("%d.%m.%Y %H:%M:%S")
    lines = [e["title"], "", f"Zeit:        {when}", f"Server:      {HOST}",
             f"Bereich:     {e['group']} / {e['key']}", f"Schweregrad: {SEVERITY_LABEL[e['severity']]}"]
    if e.get("actor"):
        lines.append(f"Benutzer:    {e['actor']}")
    if e.get("detail"):
        lines += ["", e["detail"]]
    lines += ["", "— chrony-webui (automatische Meldung)"]
    return "\n".join(lines)


def _deliver(entry: dict, cfg: dict) -> None:
    sent = {"mail": "aus", "syslog": "aus"}
    if cfg["syslog_enabled"] and cfg["syslog_host"]:
        try:
            msg = f"[{entry['group']}/{entry['key']}] {entry['title']}"
            if entry.get("detail"):
                msg += f" — {entry['detail']}"
            if entry.get("actor"):
                msg += f" (von {entry['actor']})"
            send_syslog(cfg, entry["severity"], msg)
            sent["syslog"] = "ok"
        except Exception as ex:
            sent["syslog"] = f"Fehler: {ex}"
    if entry.get("mail") and cfg["mail_enabled"] and cfg["mail_host"] and cfg["mail_to"]:
        try:
            prefix = {"recovery": "OK", "problem": SEVERITY_LABEL[entry["severity"]]}.get(
                entry["state"], SEVERITY_LABEL[entry["severity"]])
            send_mail(cfg, f"[chrony-webui {HOST}] {prefix}: {entry['title']}", _mail_body(entry))
            sent["mail"] = "ok"
        except Exception as ex:
            sent["mail"] = f"Fehler: {ex}"
    elif not entry.get("mail"):
        sent["mail"] = "nicht vorgesehen"
    with _lock:
        entry["sent"] = sent


def send_test(channel: str) -> dict:
    """Sendet synchron eine Testnachricht; liefert je Kanal {ok, detail}. Für den Test-Button in der UI."""
    cfg = get_config()
    res: dict = {}
    if channel in ("syslog", "both"):
        try:
            if not cfg["syslog_host"]:
                raise ValueError("Kein Syslog-Server eingetragen")
            send_syslog(cfg, "info", "[test] Testnachricht von chrony-webui")
            res["syslog"] = {"ok": True, "detail": f"gesendet an {cfg['syslog_host']}:{cfg['syslog_port']}/{cfg['syslog_proto']}"}
        except Exception as ex:
            res["syslog"] = {"ok": False, "detail": str(ex)}
    if channel in ("mail", "both"):
        try:
            if not (cfg["mail_host"] and cfg["mail_from"] and cfg["mail_to"]):
                raise ValueError("Server, Absender und Empfänger müssen eingetragen sein")
            send_mail(cfg, f"[chrony-webui {HOST}] Test", "Das ist eine Testnachricht von chrony-webui.\n\nWenn du sie liest, funktioniert der Mailversand.")
            res["mail"] = {"ok": True, "detail": f"gesendet an {', '.join(cfg['mail_to'])}"}
        except Exception as ex:
            res["mail"] = {"ok": False, "detail": str(ex)}
    emit("security", "notify_test", "info", "Testnachricht ausgelöst", _one_line(str(res)), mail=False, deliver=False)
    return res


# ── Ereignisse ────────────────────────────────────────────────────────────────

def emit(group: str, key: str, severity: str, title: str, detail: str = "", *, state: str = "info",
         actor: str | None = None, mail: bool = True, deliver: bool = True) -> dict:
    """Erfasst ein Ereignis (immer in der Liste) und stößt – wenn die Gruppe aktiv ist – den Versand an."""
    assert group in GROUPS and severity in SEVERITY_NUM
    entry = {"ts": int(time.time()), "group": group, "key": key, "severity": severity, "title": title,
             "detail": detail, "state": state, "actor": actor, "mail": mail, "sent": {}}
    with _lock:
        _events.appendleft(entry)
    if not deliver:
        return entry
    try:
        cfg = get_config()
    except Exception:
        return entry
    if not cfg.get(f"ev_{group}", True):
        entry["sent"] = {"mail": "Gruppe aus", "syslog": "Gruppe aus"}
        return entry
    _submit(_deliver, entry, cfg)
    return entry


def get_events() -> list[dict]:
    with _lock:
        return [dict(e) for e in _events]


# Login-Fehlversuche ----------------------------------------------------------

def login_failed(username: str, ip: str) -> None:
    now = time.time()
    with _lock:
        q = _fail_log.setdefault(ip, deque())
        q.append(now)
        while q and now - q[0] > BRUTE_WINDOW:
            q.popleft()
        count = len(q)
        burst = count >= BRUTE_LIMIT and (count == BRUTE_LIMIT or count % BRUTE_LIMIT == 0)
    emit("security", "login_failed", "warning", f"Anmeldung fehlgeschlagen: {username or '?'}", f"IP {ip}", mail=False)
    if burst:
        emit("security", "login_bruteforce", "critical", f"{count} fehlgeschlagene Anmeldungen von {ip}",
             f"innerhalb von {BRUTE_WINDOW // 60} Minuten, zuletzt als '{username or '?'}'")


def login_ok(username: str, ip: str) -> None:
    emit("security", "login_ok", "info", f"Anmeldung: {username}", f"IP {ip}", mail=False)


# ── Zustandsprüfungen ─────────────────────────────────────────────────────────

def _evaluate(key: str, group: str, bad: bool, severity: str, title: str, detail: str, cfg: dict,
              now: float | None = None, ok_title: str | None = None) -> None:
    now = time.time() if now is None else now
    with _lock:
        st = _states.setdefault(key, {"bad_since": None, "alerted": False, "last": 0.0, "sev": None})
        st.update(group=group, title=title, detail=detail, checked=now, severity=severity if bad else None)
        grace = cfg["grace_minutes"] * 60
        action = None
        if bad:
            if st["bad_since"] is None:
                st["bad_since"] = now
            if not st["alerted"]:
                if now - st["bad_since"] >= grace:
                    action = "problem"
            else:
                escalated = _RANK[severity] > _RANK[st["sev"]]
                due = cfg["repeat_hours"] > 0 and now - st["last"] >= cfg["repeat_hours"] * 3600
                if escalated or due:
                    action = "problem"
            if action:
                st.update(alerted=True, last=now, sev=severity)
        elif st["alerted"]:
            action = "recovery" if cfg["recovery"] else None
            st.update(bad_since=None, alerted=False, last=0.0, sev=None)
        else:
            st.update(bad_since=None, last=0.0, sev=None)
    if action == "problem":
        emit(group, key, severity, title, detail, state="problem")
    elif action == "recovery":
        emit(group, key, "info", f"Wieder in Ordnung: {ok_title or title}", detail, state="recovery")


def get_status() -> list[dict]:
    """Aktueller Zustand der Prüfungen (für die Anzeige): ok / pending (Karenzzeit läuft) / problem."""
    out = []
    with _lock:
        for key, st in _states.items():
            state = "problem" if st["alerted"] else ("pending" if st["bad_since"] else "ok")
            out.append({"key": key, "group": st.get("group"), "title": st.get("title"), "detail": st.get("detail"),
                        "state": state, "severity": st.get("severity"), "since": st["bad_since"],
                        "checked": st.get("checked")})
    return sorted(out, key=lambda x: x["key"])


def run_checks(now: float | None = None) -> None:
    global _last_cert_check
    cfg = get_config()
    now = time.time() if now is None else now

    active = chrony.service_active()
    _evaluate("service", "service", not active, "critical", "chrony-Dienst ist nicht aktiv",
              "systemctl is-active chrony liefert nicht 'active'", cfg, now, ok_title="chrony-Dienst läuft")
    if active:
        tracking = chrony.get_tracking()
        sources = chrony.get_sources()
        stratum = tracking.get("stratum", 0)
        good = [s for s in sources if s["state"] in ("*", "+")]
        _evaluate("sync", "sync", stratum in (0, 16) or not good, "critical", "NTP nicht synchron",
                  f"Stratum {stratum}, nutzbare Quellen: {len(good)} von {len(sources)}", cfg, now,
                  ok_title="NTP synchron")

        def _reach0(s):
            try:
                return int(s["reach"]) == 0
            except (TypeError, ValueError):
                return False
        down = [s["name"] for s in sources if _reach0(s)]
        _evaluate("sources", "sync", bool(down), "warning",
                  f"{len(down)} Zeitquelle(n) nicht erreichbar" if down else "Zeitquellen erreichbar",
                  ", ".join(down), cfg, now, ok_title="Alle Zeitquellen erreichbar")

    if now - _last_cert_check >= CERT_CHECK_EVERY or _last_cert_check == 0.0:
        _last_cert_check = now
        try:
            cert = acme.get_status()
        except Exception:
            cert = {}
        days = cert.get("days_remaining")
        if cert.get("cert_exists") and days is not None:
            sev = "critical" if days <= cfg["cert_crit_days"] else "warning"
            title = "Zertifikat abgelaufen" if days < 0 else f"Zertifikat läuft in {days} Tagen ab"
            _evaluate("cert", "cert", days <= cfg["cert_warn_days"], sev, title,
                      f"{cert.get('domain', '')} gültig bis {cert.get('not_after', '?')}", cfg, now,
                      ok_title="Zertifikat-Laufzeit ausreichend")


async def _loop() -> None:
    await asyncio.sleep(20)               # nach dem Start kurz warten (chrony/Netz)
    while True:
        try:
            await asyncio.to_thread(run_checks)
        except Exception:
            pass                          # eine fehlgeschlagene Prüfung darf die Schleife nicht beenden
        await asyncio.sleep(CHECK_INTERVAL)


def start() -> None:
    emit("security", "startup", "info", "chrony-webui gestartet", mail=False)
    asyncio.create_task(_loop())
