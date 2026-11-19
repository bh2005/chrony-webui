# chrony-webui

Web-Frontend zur Überwachung und Konfiguration eines [chrony](https://chrony-project.org/) NTP-Servers.

**Stack:** FastAPI (Python 3.12) · Vue 3 + Tailwind CSS · Nginx  
**Lizenz:** MIT

---

## Features

| | |
|---|---|
| **Status-Dashboard** | Referenz-Server, Stratum, System-Offset, Root-Delay; alle NTP-Quellen mit Sync-Status (`^*` / `^-`), Reach und Offset; Auto-Refresh alle 10 s |
| **Verlaufs-Grafiken** | System-Offset und NTP-Anfragen/s als Trend über die letzte Stunde (rollierender In-Memory-Verlauf, kein externer Store) |
| **Erlaubte Netze** | `allow`-Liste (welche Clients diesen Server als NTP-Quelle nutzen dürfen) direkt im Server-Tab verwaltbar |
| **Zugriffe** | Eigene Seite: NTP-Clients (`chronyc clients`) mit Reverse-DNS-Hostname, sortier- und filterbar, Auto-Refresh, CSV-Export; dazu ein rollierendes Web/API-Zugriffs-Log |
| **Server-Konfiguration** | Beliebig viele Zeitquellen (`server`/`pool`) mit je `prefer`, `iburst` und weiteren Optionen, Mehrfach-Eingabe, Live-Status je Quelle, Eingabeprüfung; schreibt `chrony.conf` neu und lädt chrony neu |
| **chrony.conf-Editor** | Direkte Inline-Bearbeitung der Konfigurationsdatei im Browser |
| **Dienste** | chrony-Service-Status anzeigen und neu starten |
| **Benachrichtigungen** | Meldungen per Mail (SMTP) und Syslog (RFC 5424) bei: chrony gestoppt, NTP nicht synchron, Zeitquelle nicht erreichbar, Zertifikat läuft ab sowie bei Sicherheits-/Konfigurationsereignissen; Karenzzeit, Erinnerung, „Wieder in Ordnung“, Test-Buttons, Ereignisliste |
| **Hilfe** | Kontextbezogenes Hilfe-Panel (`F1` oder `?`, passend zu Seite und Tab), ausführliches Handbuch und Tooltips an den Feldern |
| **Mein Profil** | Eigenes Passwort ändern (Klick auf den Benutzernamen in der Sidebar) |
| **Zertifikat** | TLS-Zertifikat per ACME (HTTP-01) gegen die interne step-CA ausstellen/erneuern, Status & Ablaufdatum im Blick |
| **Dark Mode** | Toggle in der Sidebar, persistiert im LocalStorage |
| **Live-Uhrzeit** | Aktuelle Uhrzeit und Datum in der Sidebar (sekundengenau) |
| **Login-Schutz** | Status-Dashboard öffentlich; Konfiguration nur nach Login |
| **Check_MK** | Local-Check-Plugin für NTP-Sync-Monitoring |
| **Swagger/OpenAPI** | Interaktive API-Dokumentation unter `/api/docs` |

---

## Schnellstart (Docker · lokal)

```bash
git clone https://github.com/bh2005/chrony-webui.git
cd chrony-webui
docker compose up --build
```

| URL | Beschreibung |
|---|---|
| http://localhost:8080 | Web-Frontend |
| http://localhost:8080/api/docs | Swagger UI |
| http://localhost:8080/health | Health-Check (JSON) |

**Standard-Login:** `admin` / `admin`

> Im Standard-Docker-Setup läuft chrony im **Mock-Modus** (`MOCK_CHRONY=true`) —  
> es werden realistische Demo-Daten angezeigt, ohne dass chrony installiert sein muss.  
> Konfigurationsänderungen werden im Arbeitsspeicher gehalten (kein echter Schreibzugriff).

---

## Projektstruktur

```
chrony-webui/
├── backend/
│   ├── main.py            # FastAPI-App, alle Endpunkte
│   ├── auth.py            # Session-Token-Auth, Passwort-Verwaltung
│   ├── chrony.py          # chronyc-Parser + Mock-Modus
│   ├── config.py          # Einstellungen via Env-Variablen
│   ├── acme.py            # ACME-Client-Wrapper (acme.sh) gegen interne step-CA
│   ├── history.py         # Rollierender In-Memory-Verlauf für Dashboard-Grafiken
│   ├── accesslog.py       # Rollierendes Web/API-Zugriffs-Log (IP, Methode, Pfad, Status)
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── views/
│   │   │   ├── LoginView.vue      # Login-Seite
│   │   │   ├── Dashboard.vue      # Status-Dashboard
│   │   │   └── Config.vue         # Konfiguration (4 Tabs)
│   │   ├── components/
│   │   │   ├── AppSidebar.vue     # Navigation + Uhrzeit + Auth
│   │   │   ├── SidebarNavLink.vue
│   │   │   └── StatCard.vue
│   │   ├── api.js                 # Axios-Wrapper
│   │   └── main.js                # Router + Guards
│   ├── Dockerfile
│   └── nginx-docker.conf
├── deploy/
│   ├── chrony-webui.service       # systemd-Unit
│   ├── nginx.conf                 # Nginx Reverse Proxy
│   ├── config.env.example         # Konfigurationsvorlage
│   └── checkmk/
│       └── chrony_webui_health    # Check_MK Local Check
└── docker-compose.yml
```

---

## Benutzerverwaltung

- **Lokale Benutzer** (SQLite `CHRONYWEBUI_DATA_DIR/app.db`, Passwörter mit scrypt) und optional **AD/LDAP-Login**.
  Beim ersten Start wird einmalig der Admin aus `CHRONYWEBUI_ADMIN_USERNAME/-PASSWORD` angelegt.
- **Rollen:** `admin` (alles, Benutzerverwaltung) und `viewer` (nur lesen: Status, Quellen, Zugriffe). Schreibende
  Endpunkte (Konfiguration, chrony.conf, Zertifikat, Neustart) verlangen `admin`; der API-Key bleibt für Check_MK & Co.
- **Verwaltung** (Menü „Benutzer“, nur Admin): Benutzer anlegen, Rolle ändern, aktivieren/deaktivieren, Passwort setzen,
  Sitzungen beenden, löschen. Der letzte aktive Admin ist geschützt.
- **Sitzungen:** Token an `users.token_version` gebunden – Passwortwechsel/-reset, Rollenwechsel, Deaktivierung und
  „Sitzungen beenden“ machen bestehende Tokens sofort ungültig.
- **AD/LDAP** (Tab „AD / LDAP“, Einstellungen in der DB): UPN-Bind (`benutzer@domäne`, kein Service-Konto nötig) oder
  Service-Konto, mehrere Server mit Failover, LDAPS mit Zertifikatsprüfung (`ldap_ca_file`, sonst System-CAs),
  Pflichtgruppe, Admin-Gruppe (setzt die Rolle bei jedem Login), verschachtelte Gruppen, Test-Button mit
  Schritt-für-Schritt-Ergebnis. AD-Benutzer entstehen beim ersten Login (Rolle `viewer`); ein lokaler Benutzer gleichen
  Namens wird nie per AD überschrieben. Standard: **aus**.
- Tests: `cd backend && python -m pytest tests` (LDAP gegen Mock).

## Benachrichtigungen

Konfiguration → Tab „Benachrichtigung“ (Einstellungen in der SQLite-DB, wirksam ohne Neustart; standardmäßig **aus**).

- **Prüfungen** (alle 30 s): chrony-Dienst, NTP-Synchronisation (Stratum 0/16 oder keine nutzbare Quelle), Zeitquellen
  (reach 0), Zertifikat-Restlaufzeit (Standard: 30 Tage Warnung, 7 Tage kritisch).
- **Ablauf:** Ein Problem wird erst nach der Karenzzeit (Standard 3 min) gemeldet; bei Verschlechterung sofort erneut,
  optional als Erinnerung (Standard 24 h) und mit „Wieder in Ordnung“.
- **Sicherheit/Änderungen:** Logins und Fehlversuche (nur Syslog; Mail ab 5 Fehlversuchen einer IP in 10 min),
  Änderungen an Konfiguration, Benutzern, AD und Zertifikat sowie Neustarts – jeweils mit Benutzername.
- **Kanäle:** SMTP (Server, Port, optional STARTTLS, Absender, bis zu 10 Empfänger) und Syslog (UDP/TCP, Facility, Tag).
  Versand im Hintergrund; Fehler stehen in der Ereignisliste.

---

## Deployment auf einem NTP-Server (nativ)

### Voraussetzungen

```bash
apt-get install -y chrony python3 python3-venv nginx
```

### 1. Backend installieren

```bash
mkdir -p /opt/chrony-webui
cp -r backend/* /opt/chrony-webui/
python3 -m venv /opt/chrony-webui/venv
/opt/chrony-webui/venv/bin/pip install -r /opt/chrony-webui/requirements.txt
```

### 2. Konfiguration anlegen

```bash
mkdir -p /etc/chrony-webui
cp deploy/config.env.example /etc/chrony-webui/config.env
nano /etc/chrony-webui/config.env
```

Mindestens `CHRONYWEBUI_ADMIN_PASSWORD` und `CHRONYWEBUI_API_KEY` setzen.

### 3. systemd-Service

```bash
cp deploy/chrony-webui.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now chrony-webui
systemctl status chrony-webui
```

### 4. Frontend bauen und deployen

```bash
cd frontend
npm ci
npm run build
mkdir -p /var/www/chrony-webui
cp -r dist/* /var/www/chrony-webui/
```

### 5. Nginx konfigurieren

```bash
cp deploy/nginx.conf /etc/nginx/sites-available/chrony-webui
ln -s /etc/nginx/sites-available/chrony-webui /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx
```

---

## Konfiguration (Env-Variablen)

Alle Variablen haben das Präfix `CHRONYWEBUI_`. Siehe auch [`deploy/config.env.example`](deploy/config.env.example).

| Variable | Standard | Beschreibung |
|---|---|---|
| `CHRONYWEBUI_ADMIN_USERNAME` | `admin` | Login-Benutzername |
| `CHRONYWEBUI_ADMIN_PASSWORD` | `admin` | Login-Passwort (bitte ändern!) |
| `CHRONYWEBUI_API_KEY` | `changeme` | API-Key für externe Tools (Check_MK etc.) |
| `CHRONYWEBUI_CHRONY_CONF_PATH` | `/etc/chrony/chrony.conf` | Pfad zur chrony.conf |
| `CHRONYWEBUI_CHRONYC_PATH` | `/usr/bin/chronyc` | Pfad zum chronyc-Binary |
| `CHRONYWEBUI_RELOAD_COMMAND` | `systemctl reload chrony` | Befehl nach Config-Änderung |
| `CHRONYWEBUI_RESTART_COMMAND` | `systemctl restart chrony` | Befehl für Service-Neustart |
| `CHRONYWEBUI_ACME_SH_PATH` | `/etc/acme/acme.sh` | Pfad zum installierten acme.sh-Client |
| `CHRONYWEBUI_ACME_CA_URL` | `https://ca.example.com/acme/acme/directory` | Directory-URL der internen step-CA |
| `CHRONYWEBUI_ACME_CERT_HOME` | `/etc/acme/certs` | acme.sh Cert-Home |
| `CHRONYWEBUI_ACME_WEBROOT` | `/var/www/chrony-webui` | Webroot für HTTP-01 (= Nginx `root`) |
| `CHRONYWEBUI_ACME_EMAIL` | `admin@example.com` | Standard-E-Mail für die Account-Registrierung |
| `CHRONYWEBUI_CERT_INSTALL_DIR` | `/etc/ssl/chrony-webui` | Zielverzeichnis für fullchain.pem/privkey.pem |
| `CHRONYWEBUI_CERT_DEPLOY_RELOAD_COMMAND` | `systemctl reload nginx` | Befehl nach Ausstellung/Erneuerung |
| `MOCK_CHRONY` | `false` | `true` = Demo-Daten ohne chrony (deckt auch das Zertifikat-Tab ab) |

---

## API-Referenz

Interaktive Dokumentation: **`/api/docs`** (Swagger UI) · **`/api/redoc`**

### Authentifizierung

Geschützte Endpunkte benötigen entweder:
- Header `X-Auth-Token: <session-token>` (Web-Login)
- Header `X-API-Key: <key>` (externe Tools, Check_MK)

### Endpunkte

| Methode | Pfad | Auth | Beschreibung |
|---|---|---|---|
| `GET` | `/health` | — | Health-Check mit Sync-Status |
| `POST` | `/auth/login` | — | Login → Session-Token |
| `POST` | `/auth/logout` | ✓ | Session beenden |
| `GET` | `/auth/me` | ✓ | Aktueller Benutzer |
| `POST` | `/auth/change-password` | ✓ | Passwort ändern |
| `GET` | `/api/status` | — | Tracking-Info + Aktivität |
| `GET` | `/api/sources` | — | Alle NTP-Quellen |
| `GET` | `/api/history` | — | Rollierender Verlauf (Offset, NTP-Anfragen/s) der letzten Stunde für die Dashboard-Grafiken |
| `GET` | `/api/clients` | ✓ | NTP-Client-IPs mit Anfrage-/Drop-Zählern (`chronyc clients`) |
| `GET` | `/api/access-log` | ✓ | Rollierendes Web/API-Zugriffs-Log (Zeit, IP, Methode, Pfad, Status) |
| `GET` | `/api/config` | ✓ | Server-Konfiguration lesen |
| `PUT` | `/api/config` | admin | Server-Konfiguration schreiben: `servers` (Liste mit `address`, `type`, `prefer`, `iburst`, `options`) und `allow`; das ältere Format `primary`/`fallback` wird weiter akzeptiert |
| `GET` | `/api/chrony-conf` | ✓ | chrony.conf als Rohtext |
| `PUT` | `/api/chrony-conf` | ✓ | chrony.conf direkt schreiben |
| `GET` | `/api/service/status` | ✓ | systemd-Service-Status |
| `POST` | `/api/service/restart` | ✓ | chrony neu starten |
| `GET` | `/api/cert/status` | ✓ | Status des ACME-Zertifikats (Domain, Aussteller, Ablauf) |
| `POST` | `/api/cert/issue` | ✓ | Zertifikat per ACME (HTTP-01) ausstellen |
| `POST` | `/api/cert/renew` | ✓ | Zertifikat erzwungen erneuern |
| `GET` | `/api/notify/settings` | ✓ | Einstellungen der Benachrichtigungen lesen |
| `PUT` | `/api/notify/settings` | admin | Einstellungen speichern (Mail, Syslog, Ereignisgruppen, Schwellen) |
| `POST` | `/api/notify/test` | admin | Testnachricht senden (`channel`: `mail`, `syslog`, `both`) |
| `GET` | `/api/notify/events` | ✓ | Letzte Ereignisse inkl. Versandstatus |
| `GET` | `/api/notify/status` | ✓ | Aktueller Zustand der Prüfungen (ok / wird beobachtet / Problem) |

### Beispiel: Login + Status abfragen

```bash
# Login
TOKEN=$(curl -s -X POST http://server/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin"}' | jq -r .token)

# Status abfragen
curl -s http://server/api/status -H "X-Auth-Token: $TOKEN" | jq .
```

---

## Check_MK Integration

Das Local-Check-Script [`deploy/checkmk/chrony_webui_health`](deploy/checkmk/chrony_webui_health) auf dem Check_MK-Agenten-Host installieren:

```bash
cp deploy/checkmk/chrony_webui_health /usr/lib/check_mk_agent/local/
chmod +x /usr/lib/check_mk_agent/local/chrony_webui_health
```

**Konfiguration via Env-Variablen** (z. B. in `/etc/check_mk/agent.conf`):

```bash
CHRONYWEBUI_URL=http://ntp-server    # Standard: http://localhost:8080
CHRONYWEBUI_TIMEOUT=5                # Standard: 5 Sekunden
```

**Erzeugte Services:**

| Service | OK | WARN | CRIT |
|---|---|---|---|
| `chrony_webui_reachable` | API erreichbar | — | Timeout / Verbindungsfehler |
| `chrony_ntp_sync` | Stratum 1–7 | Stratum ≥ 8 | Nicht synchronisiert |
| `chrony_leap_status` | Normal | Leap-Sekunde aktiv | — |

Perfdata: `stratum`, `online_sources`

---

## Empfohlene chrony.conf

```
# /etc/chrony/chrony.conf

# Primäre interne NTP-Server
server 192.0.2.35 iburst prefer
server 192.0.2.36 iburst

# Fallback: öffentliche NTP-Server (nur wenn interne nicht erreichbar)
server 0.pool.ntp.org iburst
server 1.pool.ntp.org iburst

# Drift-Datei
driftfile /var/lib/chrony/drift

# Schrittkorrektur beim Start (bis zu 1 Sekunde, max. 3 Mal)
makestep 1.0 3

# Hardware-Uhr synchronisieren
rtcsync

# Als NTP-Server für das interne Netz agieren
allow 10.0.0.0/8

# Logging
logdir /var/log/chrony
log tracking measurements statistics
```

---

## Zertifikat (ACME gegen interne step-CA)

Über den Tab **Konfiguration → Zertifikat** stellt die WebUI sich selbst ein TLS-Zertifikat
per ACME (HTTP-01) gegen die interne step-CA aus — ohne den laufenden Nginx zu stoppen
(Webroot-Modus, `.well-known/acme-challenge` wird über die bestehende Website ausgeliefert).

**Voraussetzung:** `acme.sh` ist auf dem Server installiert und bei der internen CA registriert:

```bash
sudo bash Scripts/acme/01-setup-acme-client.sh \
  --ca-url https://ca.example.com/acme/acme/directory
```

**Ablauf:**

1. Domain (CN) und optional SANs/E-Mail im Zertifikat-Tab eintragen
2. „Zertifikat anfordern" → acme.sh validiert per HTTP-01 über Nginx, Zertifikat landet in
   `CHRONYWEBUI_CERT_INSTALL_DIR` (Standard `/etc/ssl/chrony-webui`), Nginx wird per
   `CHRONYWEBUI_CERT_DEPLOY_RELOAD_COMMAND` neu geladen
3. In [`deploy/nginx.conf`](deploy/nginx.conf) den auskommentierten `443`-Server-Block aktivieren
   und `nginx -t && systemctl reload nginx`
4. „Jetzt erneuern" erzwingt eine Erneuerung; automatische Erneuerung siehe
   `Scripts/acme/03-renew-systemd.sh` (täglicher systemd-Timer, erneuert bei <30 Tagen Restlaufzeit)

Im Docker-Demo-Setup (`MOCK_CHRONY=true`) liefert der Tab Beispieldaten, ohne echte ACME-Requests.

---

## Sicherheitshinweise

- Das Admin-Passwort im Docker-Betrieb unter **Konfiguration → Konto** ändern oder in `docker-compose.yml` anpassen
- `CHRONYWEBUI_API_KEY` auf einen zufälligen Wert setzen: `openssl rand -hex 24`
- In Produktivumgebungen HTTPS via Nginx (Let's Encrypt / internes CA-Zertifikat) einrichten
- Das Backend (`localhost:8000`) **nicht** direkt exponieren — immer über Nginx
- Passwortänderungen im laufenden Betrieb gelten nur bis zum nächsten Neustart — für Persistenz `CHRONYWEBUI_ADMIN_PASSWORD` in der Env-Datei aktualisieren
