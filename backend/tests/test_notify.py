import socket
import pytest
import chrony
import notify
from conftest import login


@pytest.fixture(autouse=True)
def _sync_delivery(monkeypatch):
    """Versand direkt statt im Hintergrund-Pool; Zustand je Test leeren."""
    monkeypatch.setattr(notify, "_submit", lambda fn, *a: fn(*a))
    notify._events.clear(); notify._states.clear(); notify._fail_log.clear()
    notify._last_cert_check = 0.0
    yield


class FakeSMTP:
    sent = []

    def __init__(self, host, port, timeout=None):
        self.host, self.port = host, port

    def __enter__(self): return self
    def __exit__(self, *a): return False
    def starttls(self, context=None): self.tls = True
    def send_message(self, msg): FakeSMTP.sent.append((self.host, self.port, msg))


@pytest.fixture()
def fake_smtp(monkeypatch):
    FakeSMTP.sent = []
    monkeypatch.setattr(notify.smtplib, "SMTP", FakeSMTP)
    return FakeSMTP


@pytest.fixture()
def udp_sink():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0)); s.settimeout(2)
    yield s, s.getsockname()[1]
    s.close()


def recv_all(sock, wait=0.4):
    """Alle bis jetzt eingegangenen Syslog-Pakete (das Speichern der Einstellungen sendet selbst eine Meldung)."""
    sock.settimeout(wait)
    out = []
    try:
        while True:
            out.append(sock.recvfrom(4096)[0].decode())
    except socket.timeout:
        return out


def put(client, admin, **kw):
    r = client.put("/api/notify/settings", headers=admin, json=kw)
    assert r.status_code == 200, r.text
    return r.json()


SYSLOG = lambda port: dict(syslog_enabled=True, syslog_host="127.0.0.1", syslog_port=port, syslog_proto="udp")
MAIL = dict(mail_enabled=True, mail_host="mail.example.net", mail_from="chrony@example.net", mail_to="a@example.net, b@example.net")


# ── Einstellungen ─────────────────────────────────────────────────────────────

def test_defaults_and_roundtrip(client, admin):
    cfg = client.get("/api/notify/settings", headers=admin).json()
    assert cfg["mail_enabled"] is False and cfg["syslog_enabled"] is False
    assert cfg["grace_minutes"] == 3 and cfg["cert_warn_days"] == 30 and cfg["ev_security"] is True
    out = put(client, admin, **MAIL, grace_minutes=5)
    assert out["mail_to"] == ["a@example.net", "b@example.net"] and out["grace_minutes"] == 5
    assert client.get("/api/notify/settings", headers=admin).json()["mail_host"] == "mail.example.net"


@pytest.mark.parametrize("bad", [
    {"mail_enabled": True},                                            # Server/Absender/Empfaenger fehlen
    {"syslog_enabled": True},                                          # Syslog-Server fehlt
    {"mail_to": "kein-mail"},
    {"mail_to": "a@example.net\nBcc: x@evil.net"},                     # Header-Injection
    {"mail_from": "a@example.net\nBcc: x"},
    {"mail_host": "mail host"},
    {"syslog_proto": "http"},
    {"syslog_facility": "foo"},
    {"syslog_tag": "bad tag"},
    {"mail_port": 70000},
    {"grace_minutes": -1},
    {"cert_warn_days": 5, "cert_crit_days": 10},
])
def test_invalid_settings_rejected(client, admin, bad):
    assert client.put("/api/notify/settings", headers=admin, json=bad).status_code == 400


def test_viewer_can_read_not_change(client, admin):
    client.post("/api/users", headers=admin, json={"username": "viewer3", "password": "Passwort-123", "role": "viewer"})
    v = login(client, "viewer3", "Passwort-123")
    assert client.get("/api/notify/settings", headers=v).status_code == 200
    assert client.get("/api/notify/events", headers=v).status_code == 200
    assert client.put("/api/notify/settings", headers=v, json={"grace_minutes": 1}).status_code == 403
    assert client.post("/api/notify/test", headers=v, json={"channel": "both"}).status_code == 403


# ── Versand ───────────────────────────────────────────────────────────────────

def test_syslog_message_format(client, admin, udp_sink):
    sock, port = udp_sink
    put(client, admin, **SYSLOG(port), syslog_facility="local3", syslog_tag="ntp-ui")
    notify.emit("sync", "demo", "critical", "NTP nicht synchron", "Stratum 0", actor="admin")
    line = [l for l in recv_all(sock) if "[sync/demo]" in l][0]
    # <PRI>: local3 = 19, critical = 2 -> 19*8+2 = 154
    assert line.startswith("<154>1 ") and " ntp-ui " in line
    assert line.endswith("[sync/demo] NTP nicht synchron — Stratum 0 (von admin)")


def test_mail_subject_and_recipients(client, admin, fake_smtp):
    put(client, admin, **MAIL)
    notify.emit("service", "service", "critical", "chrony-Dienst ist nicht aktiv", "Details", state="problem")
    (host, port, msg), = fake_smtp.sent
    assert (host, port) == ("mail.example.net", 25)
    assert msg["To"] == "a@example.net, b@example.net" and msg["From"] == "chrony@example.net"
    assert msg["Subject"].endswith("KRITISCH: chrony-Dienst ist nicht aktiv")
    assert "Details" in msg.get_content()


def test_recovery_subject_says_ok(client, admin, fake_smtp):
    put(client, admin, **MAIL)
    notify.emit("sync", "sync", "info", "Wieder in Ordnung: NTP synchron", state="recovery")
    assert fake_smtp.sent[0][2]["Subject"].split("] ", 1)[1].startswith("OK: ")


def test_group_switch_off_blocks_delivery(client, admin, fake_smtp, udp_sink):
    sock, port = udp_sink
    put(client, admin, **MAIL, **SYSLOG(port), ev_security=False)
    recv_all(sock)                                                     # evtl. Meldung vom Speichern verwerfen
    e = notify.emit("security", "config_changed", "info", "x")
    assert fake_smtp.sent == [] and e["sent"]["mail"] == "Gruppe aus"
    assert recv_all(sock) == []
    assert notify.get_events()[0]["key"] == "config_changed"           # in der Liste bleibt es trotzdem


def test_delivery_errors_are_recorded_not_raised(client, admin, monkeypatch):
    put(client, admin, **MAIL)
    def boom(*a, **k): raise OSError("Verbindung abgelehnt")
    monkeypatch.setattr(notify.smtplib, "SMTP", boom)
    e = notify.emit("sync", "sync", "critical", "t", state="problem")
    assert e["sent"]["mail"].startswith("Fehler:") and "abgelehnt" in e["sent"]["mail"]


def test_test_endpoint(client, admin, fake_smtp, udp_sink):
    sock, port = udp_sink
    put(client, admin, **MAIL, **SYSLOG(port))
    r = client.post("/api/notify/test", headers=admin, json={"channel": "both"}).json()
    assert r["mail"]["ok"] and r["syslog"]["ok"]
    assert any("[test]" in l for l in recv_all(sock)) and len(fake_smtp.sent) == 1
    assert client.post("/api/notify/test", headers=admin, json={"channel": "ftp"}).status_code == 400


def test_test_endpoint_reports_missing_config(client, admin):
    r = client.post("/api/notify/test", headers=admin, json={"channel": "both"}).json()
    assert not r["mail"]["ok"] and not r["syslog"]["ok"]


# ── Zustandslogik ─────────────────────────────────────────────────────────────

def cfg(**kw):
    c = notify.get_config()
    c.update(kw)
    return c


def test_problem_only_after_grace_then_recovery(client):
    c = cfg(grace_minutes=3, repeat_hours=0, recovery=True)
    ev = lambda: [e for e in notify.get_events() if e["key"] == "k"]
    notify._evaluate("k", "sync", True, "critical", "Problem", "d", c, now=1000)
    notify._evaluate("k", "sync", True, "critical", "Problem", "d", c, now=1100)    # 100 s < 180 s
    assert ev() == []
    assert notify.get_status()[0]["state"] == "pending"
    notify._evaluate("k", "sync", True, "critical", "Problem", "d", c, now=1200)    # 200 s >= 180 s
    assert [e["state"] for e in ev()] == ["problem"]
    notify._evaluate("k", "sync", True, "critical", "Problem", "d", c, now=5000)    # kein Repeat (0)
    assert len(ev()) == 1 and notify.get_status()[0]["state"] == "problem"
    notify._evaluate("k", "sync", False, "critical", "Problem", "d", c, now=5100, ok_title="Alles gut")
    assert [e["state"] for e in ev()] == ["recovery", "problem"]
    assert ev()[0]["title"] == "Wieder in Ordnung: Alles gut"
    notify._evaluate("k", "sync", False, "critical", "Problem", "d", c, now=5200)
    assert len(ev()) == 2                                                            # nur einmal Recovery


def test_short_flap_causes_no_alert(client):
    c = cfg(grace_minutes=3)
    notify._evaluate("k", "sync", True, "critical", "P", "d", c, now=0)
    notify._evaluate("k", "sync", False, "critical", "P", "d", c, now=60)
    assert [e for e in notify.get_events() if e["key"] == "k"] == []


def test_repeat_and_escalation(client):
    c = cfg(grace_minutes=0, repeat_hours=2)
    n = lambda: len([e for e in notify.get_events() if e["key"] == "k"])
    notify._evaluate("k", "cert", True, "warning", "P", "d", c, now=0)
    assert n() == 1
    notify._evaluate("k", "cert", True, "warning", "P", "d", c, now=3600)           # 1 h < 2 h
    assert n() == 1
    notify._evaluate("k", "cert", True, "warning", "P", "d", c, now=7300)           # Erinnerung
    assert n() == 2
    notify._evaluate("k", "cert", True, "critical", "P", "d", c, now=7400)          # Eskalation sofort
    assert n() == 3


def test_recovery_can_be_disabled(client):
    c = cfg(grace_minutes=0, recovery=False)
    notify._evaluate("k", "sync", True, "critical", "P", "d", c, now=0)
    notify._evaluate("k", "sync", False, "critical", "P", "d", c, now=10)
    assert [e["state"] for e in notify.get_events() if e["key"] == "k"] == ["problem"]


# ── Prüfungen gegen chrony ────────────────────────────────────────────────────

def test_run_checks_all_ok_in_mock(client, monkeypatch):
    monkeypatch.setattr(notify.acme, "get_status", lambda: {"cert_exists": True, "days_remaining": 80, "domain": "x", "not_after": "y"})
    monkeypatch.setattr(chrony, "get_sources", lambda: [{"name": "10.0.0.1", "state": "*", "reach": "377", "stratum": 1}])
    notify.run_checks(now=1000)
    st = {s["key"]: s["state"] for s in notify.get_status()}
    assert st == {"service": "ok", "sync": "ok", "sources": "ok", "cert": "ok"}
    assert [e for e in notify.get_events() if e["state"] == "problem"] == []


def test_service_down_alerts_and_skips_sync_check(client, admin, monkeypatch):
    put(client, admin, grace_minutes=0)
    monkeypatch.setattr(chrony, "service_active", lambda: False)
    monkeypatch.setattr(notify.acme, "get_status", lambda: {})
    notify.run_checks(now=1000)
    keys = [e["key"] for e in notify.get_events() if e["state"] == "problem"]
    assert keys == ["service"]                                                       # kein Doppelalarm "sync"


def test_unreachable_sources_and_not_synced(client, admin, monkeypatch):
    put(client, admin, grace_minutes=0)
    monkeypatch.setattr(chrony, "get_tracking", lambda: {"stratum": 0})
    monkeypatch.setattr(chrony, "get_sources", lambda: [
        {"name": "ptbtime1.ptb.de", "state": "?", "reach": "0", "stratum": 0},
        {"name": "10.0.0.1", "state": "?", "reach": "000", "stratum": 0}])
    monkeypatch.setattr(notify.acme, "get_status", lambda: {})
    notify.run_checks(now=1000)
    probs = {e["key"]: e for e in notify.get_events() if e["state"] == "problem"}
    assert set(probs) == {"sync", "sources"}
    assert probs["sync"]["severity"] == "critical" and probs["sources"]["severity"] == "warning"
    assert probs["sources"]["detail"] == "ptbtime1.ptb.de, 10.0.0.1"


def test_cert_thresholds(client, admin, monkeypatch):
    put(client, admin, grace_minutes=0, cert_warn_days=30, cert_crit_days=7)
    def status(days): return lambda: {"cert_exists": True, "days_remaining": days, "domain": "d", "not_after": "n"}
    monkeypatch.setattr(notify.acme, "get_status", status(20))
    notify.run_checks(now=0)
    e = [e for e in notify.get_events() if e["key"] == "cert"][0]
    assert e["severity"] == "warning" and "20 Tagen" in e["title"]
    monkeypatch.setattr(notify.acme, "get_status", status(3))
    notify.run_checks(now=1000)                                                      # Eskalation auf kritisch
    assert [e["severity"] for e in notify.get_events() if e["key"] == "cert"][0] == "critical"
    monkeypatch.setattr(notify.acme, "get_status", status(-1))
    n = len([e for e in notify.get_events() if e["key"] == "cert"])
    notify.run_checks(now=2000)
    assert len([e for e in notify.get_events() if e["key"] == "cert"]) == n          # gleiche Stufe: keine Doppelmeldung
    assert [s["title"] for s in notify.get_status() if s["key"] == "cert"] == ["Zertifikat abgelaufen"]


# ── Hooks ─────────────────────────────────────────────────────────────────────

def test_failed_logins_and_bruteforce(client, admin, fake_smtp):
    put(client, admin, **MAIL)
    for _ in range(5):
        assert client.post("/auth/login", json={"username": "admin", "password": "falsch"}).status_code == 401
    keys = [e["key"] for e in notify.get_events()]
    assert keys.count("login_failed") == 5 and keys.count("login_bruteforce") == 1
    assert len(fake_smtp.sent) == 1 and "5 fehlgeschlagene Anmeldungen" in fake_smtp.sent[0][2]["Subject"]


def test_successful_login_event_has_no_mail(client, fake_smtp, admin):
    put(client, admin, **MAIL)
    fake_smtp.sent.clear()
    client.post("/auth/login", json={"username": "admin", "password": "Start-Passwort-1"})
    e = [e for e in notify.get_events() if e["key"] == "login_ok"][0]
    assert e["mail"] is False and fake_smtp.sent == []


def test_admin_actions_create_events(client, admin):
    client.put("/api/config", headers=admin, json={"servers": [{"address": "ntp01.example.net"}, {"address": "ntp02.example.net"}], "allow": ["10.0.0.0/8"]})
    client.post("/api/users", headers=admin, json={"username": "neu1", "password": "Passwort-123"})
    client.post("/api/service/restart", headers=admin)
    client.post("/auth/change-password", headers=admin, json={"current_password": "Start-Passwort-1", "new_password": "Neues-Passwort-9"})
    ev = {e["key"]: e for e in notify.get_events()}
    assert ev["config_changed"]["actor"] == "admin" and "ntp01.example.net, ntp02.example.net" in ev["config_changed"]["detail"]
    assert "10.0.0.0/8" in ev["config_changed"]["detail"]
    assert ev["user_created"]["title"].endswith("neu1")
    assert ev["service_restart"]["severity"] == "warning" and ev["password_changed"]["actor"] == "admin"


def test_events_and_status_endpoints(client, admin):
    notify.emit("security", "demo", "info", "Hallo")
    assert client.get("/api/notify/events", headers=admin).json()[0]["title"] == "Hallo"
    assert isinstance(client.get("/api/notify/status", headers=admin).json(), list)
    assert client.get("/api/notify/events").status_code == 401
