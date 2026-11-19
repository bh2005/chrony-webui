import copy
import chrony
import pytest
from conftest import login


@pytest.fixture(autouse=True)
def _restore_mock_config():
    saved = copy.deepcopy(chrony._mock_config)
    yield
    chrony._mock_config.clear()
    chrony._mock_config.update(saved)


def test_config_returns_servers_and_legacy_groups(client, admin):
    cfg = client.get("/api/config", headers=admin).json()
    assert len(cfg["servers"]) == 4
    assert cfg["servers"][0] == {"address": "192.0.2.35", "type": "server", "prefer": True, "iburst": True, "options": ""}
    assert [s["address"] for s in cfg["primary"]] == ["192.0.2.35"]       # Legacy: nur prefer-Eintraege
    assert len(cfg["fallback"]) == 3


def test_more_than_two_servers_with_own_options(client, admin):
    body = {"servers": [
        {"address": "ntp01.example.net", "prefer": True,  "iburst": True},
        {"address": "ntp02.example.net", "prefer": True,  "iburst": True},
        {"address": "ntp03.example.net", "prefer": False, "iburst": True, "options": "minpoll 4 maxpoll 8"},
        {"address": "pool.ntp.org", "type": "pool", "iburst": True, "options": "maxsources 3"},
    ], "allow": ["10.0.0.0/8"]}
    assert client.put("/api/config", headers=admin, json=body).status_code == 200
    cfg = client.get("/api/config", headers=admin).json()
    assert [s["address"] for s in cfg["servers"]] == ["ntp01.example.net", "ntp02.example.net", "ntp03.example.net", "pool.ntp.org"]
    assert cfg["servers"][2]["options"] == "minpoll 4 maxpoll 8"
    assert cfg["servers"][3]["type"] == "pool"
    assert [s["address"] for s in cfg["primary"]] == ["ntp01.example.net", "ntp02.example.net"]


def test_legacy_primary_fallback_still_works(client, admin):
    r = client.put("/api/config", headers=admin, json={"primary": ["a.example.net"], "fallback": ["b.example.net"]})
    assert r.status_code == 200
    cfg = client.get("/api/config", headers=admin).json()
    assert [(s["address"], s["prefer"]) for s in cfg["servers"]] == [("a.example.net", True), ("b.example.net", False)]


@pytest.mark.parametrize("entry", [
    {"address": "bad host"},                       # Leerzeichen
    {"address": "x.example.net\nallow all"},       # Zeilenumbruch / Einschleusen einer Direktive
    {"address": "ok.example.net", "type": "peer"},  # unbekannter Typ
    {"address": "ok.example.net", "options": "iburst;rm"},   # unzulaessige Option
])
def test_invalid_entries_rejected(client, admin, entry):
    r = client.put("/api/config", headers=admin, json={"servers": [entry]})
    assert r.status_code == 400, r.text


def test_duplicate_and_empty_rejected(client, admin):
    dup = {"servers": [{"address": "a.example.net"}, {"address": "A.example.net"}]}
    assert client.put("/api/config", headers=admin, json=dup).status_code == 400
    assert client.put("/api/config", headers=admin, json={"servers": [{"address": "  "}]}).status_code == 400
    # leere Zeilen neben gueltigen Eintraegen werden ignoriert
    ok = {"servers": [{"address": "a.example.net"}, {"address": ""}]}
    assert client.put("/api/config", headers=admin, json=ok).status_code == 200
    assert len(client.get("/api/config", headers=admin).json()["servers"]) == 1


def test_invalid_allow_rejected(client, admin):
    r = client.put("/api/config", headers=admin, json={"servers": [{"address": "a.example.net"}], "allow": ["10.0.0.0/8 extra"]})
    assert r.status_code == 400


def test_viewer_cannot_change_servers(client, admin):
    client.post("/api/users", headers=admin, json={"username": "viewer2", "password": "Passwort-123", "role": "viewer"})
    v = login(client, "viewer2", "Passwort-123")
    assert client.put("/api/config", headers=v, json={"servers": [{"address": "a.example.net"}]}).status_code == 403


def test_clients_have_hostname_field(client, admin):
    rows = client.get("/api/clients", headers=admin).json()
    assert rows and all("hostname" in c for c in rows)


def test_write_conf_file_keeps_other_lines(tmp_path, monkeypatch):
    """Echter Schreibpfad (ohne Mock): Nicht-Server-Zeilen bleiben, server/pool/allow werden ersetzt."""
    conf = tmp_path / "chrony.conf"
    conf.write_text("server old iburst prefer\nallow 1.2.3.0/24\ndriftfile /var/lib/chrony/drift\nmakestep 1.0 3\n")
    monkeypatch.setattr(chrony, "MOCK", False)
    monkeypatch.setattr(chrony.settings, "chrony_conf_path", str(conf))
    monkeypatch.setattr(chrony.subprocess, "run", lambda *a, **k: None)   # kein echtes Reload
    chrony.write_servers(
        [{"address": "ntp01", "prefer": True, "iburst": True},
         {"address": "ntp02", "prefer": False, "iburst": True, "options": "minpoll 4"},
         {"address": "ntp03", "type": "pool", "prefer": False, "iburst": False}],
        ["10.0.0.0/8"],
    )
    text = conf.read_text()
    assert text.splitlines()[:5] == ["server ntp01 iburst prefer", "server ntp02 iburst minpoll 4", "pool ntp03", "allow 10.0.0.0/8", "driftfile /var/lib/chrony/drift"]
    assert "makestep 1.0 3" in text and "server old" not in text
    parsed = chrony.get_config()
    assert [s["address"] for s in parsed["servers"]] == ["ntp01", "ntp02", "ntp03"]
    assert parsed["servers"][1]["options"] == "minpoll 4" and parsed["servers"][2]["type"] == "pool"
    assert parsed["allow"] == ["10.0.0.0/8"]
