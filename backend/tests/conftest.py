import os, sys, tempfile
import pytest

_TMP = tempfile.mkdtemp(prefix="chronywebui-test-")
os.environ["CHRONYWEBUI_DATA_DIR"] = _TMP
os.environ["MOCK_CHRONY"] = "true"
os.environ["CHRONYWEBUI_ADMIN_USERNAME"] = "admin"
os.environ["CHRONYWEBUI_ADMIN_PASSWORD"] = "Start-Passwort-1"
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.path.insert(0, os.path.dirname(__file__))


@pytest.fixture()
def client():
    """Frische DB und frische Sitzungen je Test."""
    import auth, db
    from fastapi.testclient import TestClient
    import main
    if os.path.exists(db._path()):
        os.remove(db._path())
    auth._tokens.clear()
    with TestClient(main.app) as c:     # Startup-Event ruft auth.init() (legt den Start-Admin an)
        auth._tokens.clear()
        yield c


def login(client, user="admin", pw="Start-Passwort-1"):
    r = client.post("/auth/login", json={"username": user, "password": pw})
    assert r.status_code == 200, r.text
    return {"X-Auth-Token": r.json()["token"]}


@pytest.fixture()
def admin(client):
    return login(client)
