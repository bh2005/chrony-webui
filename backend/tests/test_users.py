import ldap_auth
from conftest import login


def make(client, admin, name="viewer1", role="viewer", pw="Passwort-123"):
    r = client.post("/api/users", headers=admin, json={"username": name, "password": pw, "role": role})
    assert r.status_code == 200, r.text
    return r.json()


def test_seed_admin_and_login(client):
    r = client.post("/auth/login", json={"username": "admin", "password": "Start-Passwort-1"})
    assert r.status_code == 200
    assert r.json()["user"]["role"] == "admin"
    assert "password_hash" not in r.json()["user"]
    assert client.post("/auth/login", json={"username": "admin", "password": "falsch"}).status_code == 401


def test_me_and_logout(client, admin):
    me = client.get("/auth/me", headers=admin).json()
    assert me["username"] == "admin" and me["role"] == "admin" and me["source"] == "local"
    assert client.post("/auth/logout", headers=admin).status_code == 200
    assert client.get("/auth/me", headers=admin).status_code == 401


def test_viewer_is_read_only(client, admin):
    make(client, admin)
    v = login(client, "viewer1", "Passwort-123")
    assert client.get("/api/users", headers=v).status_code == 403
    assert client.post("/api/service/restart", headers=v).status_code == 403
    assert client.put("/api/config", headers=v, json={}).status_code == 403
    assert client.get("/api/clients", headers=v).status_code == 200      # Lesen ist erlaubt


def test_create_user_validation(client, admin):
    assert client.post("/api/users", headers=admin, json={"username": "x y", "password": "Passwort-123"}).status_code == 400
    assert client.post("/api/users", headers=admin, json={"username": "kurz", "password": "abc"}).status_code == 400
    assert client.post("/api/users", headers=admin, json={"username": "u", "password": "Passwort-123", "role": "root"}).status_code == 400
    make(client, admin, "dup")
    assert client.post("/api/users", headers=admin, json={"username": "DUP", "password": "Passwort-123"}).status_code == 409


def test_change_role_ends_sessions(client, admin):
    u = make(client, admin)
    v = login(client, "viewer1", "Passwort-123")
    assert client.put(f"/api/users/{u['id']}", headers=admin, json={"role": "admin"}).status_code == 200
    assert client.get("/auth/me", headers=v).status_code == 401           # alte Sitzung beendet
    assert login(client, "viewer1", "Passwort-123")


def test_deactivate_blocks_login(client, admin):
    u = make(client, admin)
    client.put(f"/api/users/{u['id']}", headers=admin, json={"active": False})
    assert client.post("/auth/login", json={"username": "viewer1", "password": "Passwort-123"}).status_code == 401


def test_admin_password_reset(client, admin):
    u = make(client, admin)
    v = login(client, "viewer1", "Passwort-123")
    assert client.post(f"/api/users/{u['id']}/reset-password", headers=admin, json={"new_password": "neu"}).status_code == 400
    assert client.post(f"/api/users/{u['id']}/reset-password", headers=admin, json={"new_password": "Neues-Passwort-1"}).status_code == 200
    assert client.get("/auth/me", headers=v).status_code == 401
    assert client.post("/auth/login", json={"username": "viewer1", "password": "Passwort-123"}).status_code == 401
    assert login(client, "viewer1", "Neues-Passwort-1")


def test_change_own_password_keeps_caller_logged_in(client, admin):
    r = client.post("/auth/change-password", headers=admin,
                    json={"current_password": "falsch", "new_password": "Neues-Passwort-1"})
    assert r.status_code == 401
    r = client.post("/auth/change-password", headers=admin,
                    json={"current_password": "Start-Passwort-1", "new_password": "Neues-Passwort-1"})
    assert r.status_code == 200
    assert client.get("/auth/me", headers=admin).status_code == 401              # alte Sitzung weg
    assert client.get("/auth/me", headers={"X-Auth-Token": r.json()["token"]}).status_code == 200
    assert login(client, "admin", "Neues-Passwort-1")


def test_revoke_sessions(client, admin):
    u = make(client, admin)
    v = login(client, "viewer1", "Passwort-123")
    assert client.post(f"/api/users/{u['id']}/revoke-sessions", headers=admin).status_code == 200
    assert client.get("/auth/me", headers=v).status_code == 401


def test_last_admin_protected(client, admin):
    me = client.get("/auth/me", headers=admin).json()
    assert client.put(f"/api/users/{me['id']}", headers=admin, json={"role": "viewer"}).status_code == 400
    assert client.put(f"/api/users/{me['id']}", headers=admin, json={"active": False}).status_code == 400
    assert client.delete(f"/api/users/{me['id']}", headers=admin).status_code == 400
    other = make(client, admin, "zweiter", "admin")
    assert other["role"] == "admin"
    assert client.put(f"/api/users/{me['id']}", headers=admin, json={"role": "viewer"}).status_code == 200


def test_delete_user(client, admin):
    u = make(client, admin)
    assert client.delete(f"/api/users/{u['id']}", headers=admin).status_code == 200
    assert client.post("/auth/login", json={"username": "viewer1", "password": "Passwort-123"}).status_code == 401


# ── LDAP ──────────────────────────────────────────────────────────────────────

class FakeEntry:
    def __init__(self, member_of):
        self.entry_dn = "CN=Max Muster,OU=Users,DC=corp,DC=example,DC=com"
        self._v = {"displayName": "Max Muster", "mail": "max@example.com", "memberOf": member_of,
                   "userAccountControl": 512, "distinguishedName": self.entry_dn}

    def __getattr__(self, name):
        val = self.__dict__["_v"].get(name)

        class V:
            value = val
        return V


class FakeConn:
    def __init__(self, entries):
        self.entries = entries

    def search(self, *a, **k):
        pass

    def unbind(self):
        pass


def _ldap_on(client, admin, **extra):
    cfg = {"ldap_enabled": True, "ldap_url": "ldaps://dc1.example:636", "ldap_domain": "example.com"}
    cfg.update(extra)
    assert client.put("/api/ldap/settings", headers=admin, json=cfg).status_code == 200


def _fake_open(monkeypatch, groups=(), valid="geheim", reachable=True):
    def fake(url, user, password, settings):
        if not reachable:
            return None, "unavailable", "timeout"
        if password != valid:
            return None, "invalid", "bad"
        return FakeConn([FakeEntry(list(groups))]), None, ""
    monkeypatch.setattr(ldap_auth, "_open", fake)


def test_ldap_disabled_by_default(client):
    assert client.post("/auth/login", json={"username": "mmuster", "password": "x"}).status_code == 401


def test_ldap_login_creates_viewer(client, admin, monkeypatch):
    _ldap_on(client, admin)
    _fake_open(monkeypatch)
    r = client.post("/auth/login", json={"username": "mmuster", "password": "geheim"})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["source"] == "ldap" and r.json()["user"]["role"] == "viewer"
    assert r.json()["user"]["full_name"] == "Max Muster"
    assert client.post("/auth/login", json={"username": "mmuster", "password": "falsch"}).status_code == 401


def test_ldap_admin_group_sets_role(client, admin, monkeypatch):
    grp = "CN=NTP-Admins,OU=Groups,DC=corp,DC=example,DC=com"
    _ldap_on(client, admin, ldap_admin_group=grp, ldap_nested_groups=False)
    _fake_open(monkeypatch, groups=[grp])
    assert client.post("/auth/login", json={"username": "mmuster", "password": "geheim"}).json()["user"]["role"] == "admin"
    _fake_open(monkeypatch, groups=[])       # Gruppenverlust → Rolle fällt beim nächsten Login zurück
    assert client.post("/auth/login", json={"username": "mmuster", "password": "geheim"}).json()["user"]["role"] == "viewer"


def test_ldap_manual_role_kept_without_admin_group(client, admin, monkeypatch):
    _ldap_on(client, admin)
    _fake_open(monkeypatch)
    uid = client.post("/auth/login", json={"username": "mmuster", "password": "geheim"}).json()["user"]["id"]
    client.put(f"/api/users/{uid}", headers=admin, json={"role": "admin"})
    assert client.post("/auth/login", json={"username": "mmuster", "password": "geheim"}).json()["user"]["role"] == "admin"


def test_ldap_required_group_and_unavailable(client, admin, monkeypatch):
    _ldap_on(client, admin, ldap_required_group="CN=Muss,DC=x", ldap_nested_groups=False)
    _fake_open(monkeypatch, groups=[])
    assert client.post("/auth/login", json={"username": "mmuster", "password": "geheim"}).status_code == 403
    _fake_open(monkeypatch, reachable=False)
    assert client.post("/auth/login", json={"username": "mmuster", "password": "geheim"}).status_code == 503


def test_ldap_never_overrides_local_user(client, admin, monkeypatch):
    _ldap_on(client, admin)
    _fake_open(monkeypatch)
    # lokaler 'admin' bleibt lokal: das AD-Passwort 'geheim' darf nicht funktionieren
    assert client.post("/auth/login", json={"username": "admin", "password": "geheim"}).status_code == 401


def test_ldap_user_has_no_local_password_and_can_be_deactivated(client, admin, monkeypatch):
    _ldap_on(client, admin)
    _fake_open(monkeypatch)
    uid = client.post("/auth/login", json={"username": "mmuster", "password": "geheim"}).json()["user"]["id"]
    assert client.post(f"/api/users/{uid}/reset-password", headers=admin, json={"new_password": "Neues-Passwort-1"}).status_code == 400
    client.put(f"/api/users/{uid}", headers=admin, json={"active": False})
    assert client.post("/auth/login", json={"username": "mmuster", "password": "geheim"}).status_code == 403


def test_ldap_settings_api_and_test(client, admin, monkeypatch):
    s = client.get("/api/ldap/settings", headers=admin).json()
    assert s["ldap_enabled"] == "false" and "ldap_bind_password" not in s
    assert client.put("/api/ldap/settings", headers=admin, json={"ldap_default_role": "root"}).status_code == 400
    _ldap_on(client, admin)
    _fake_open(monkeypatch)
    r = client.post("/api/ldap/test", headers=admin, json={"username": "mmuster", "password": "geheim"}).json()
    assert r["ok"] is True and r["user"]["username"] == "mmuster"
    assert len(client.get("/api/users", headers=admin).json()) == 1      # Test legt keinen Benutzer an
    make(client, admin)
    vh = login(client, "viewer1", "Passwort-123")
    assert client.get("/api/ldap/settings", headers=vh).status_code == 403
