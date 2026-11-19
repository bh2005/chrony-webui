// Inhalt der Hilfe-Seite (statisch, eigener Code – kein Benutzerinhalt, daher als HTML einbindbar).
// Aufbau: Abschnitte mit id, Titel und HTML-Text. Die Suche in Help.vue durchsucht Titel und Text.

const k = (t) => `<code class="font-mono text-ks-600 dark:text-ks-300">${t}</code>`

export const helpSections = [
  {
    id: 'ueberblick',
    title: 'Überblick',
    html: `
      <p>Die chrony-webui verwaltet einen NTP-Server auf Basis von <strong>chrony</strong>: Sie zeigt den Zustand, pflegt die Zeitquellen und erlaubten Netze, zeigt, wer den Server abfragt, und meldet Probleme per Mail und Syslog.</p>
      <table class="help-table">
        <tr><th>Seite</th><th>Wofür</th></tr>
        <tr><td><strong>Status</strong></td><td>Zustand von chrony, Zeitquellen und Verlauf (Offset, Anfragen pro Sekunde). Ohne Anmeldung sichtbar.</td></tr>
        <tr><td><strong>Zugriffe</strong></td><td>Clients, die den Server per NTP abfragen, und Zugriffe auf die WebUI.</td></tr>
        <tr><td><strong>Konfiguration</strong></td><td>Zeitquellen, erlaubte Netze, chrony.conf, Dienst, Zertifikat und Benachrichtigungen.</td></tr>
        <tr><td><strong>Benutzer</strong></td><td>Benutzer, Rollen und Anbindung an das Active Directory (nur Administratoren).</td></tr>
        <tr><td><strong>Mein Profil</strong></td><td>Klick auf den Benutzernamen unten in der Seitenleiste: Passwort ändern.</td></tr>
      </table>
      <p><strong>Rollen:</strong> ${k('admin')} darf alles ändern, ${k('viewer')} darf alles ansehen, aber nichts ändern. Tooltips (das kleine ⓘ) erklären die einzelnen Felder. Mit <strong>F1</strong> oder <strong>?</strong> öffnet sich rechts eine Hilfe zur aktuellen Seite.</p>`,
  },
  {
    id: 'status',
    title: 'Status lesen: Stratum, Offset, Reach',
    html: `
      <ul>
        <li><strong>Stratum</strong> – Abstand zur Referenzuhr. 1 = direkt an einer Funk- oder Atomuhr, 2 = von einem Stratum-1-Server usw. <strong>0 oder 16 bedeutet: nicht synchron.</strong></li>
        <li><strong>Offset</strong> – wie weit die Systemuhr zuletzt von der Zeitquelle abwich. Im Normalfall Mikrosekunden bis wenige Millisekunden.</li>
        <li><strong>Reach</strong> – die Erfolge der letzten 8 Abfragen an eine Quelle als Oktalzahl. ${k('377')} = alle 8 beantwortet, ${k('0')} = keine Antwort.</li>
        <li><strong>Poll</strong> – Abfrageintervall als Zweierpotenz in Sekunden (6 = 64 s, 10 = 1024 s).</li>
      </ul>
      <p>Symbole bei den Quellen (aus ${k('chronyc sources')}):</p>
      <table class="help-table">
        <tr><td>${k('*')}</td><td>aktuell als Zeitgeber genutzt</td></tr>
        <tr><td>${k('+')}</td><td>brauchbar, wird in die Berechnung einbezogen</td></tr>
        <tr><td>${k('-')}</td><td>erreichbar, aber verworfen (zu ungenau)</td></tr>
        <tr><td>${k('?')}</td><td>nicht erreichbar oder noch keine Antwort</td></tr>
        <tr><td>${k('x')}</td><td>falsch gehend (falseticker) – weicht von den anderen ab</td></tr>
        <tr><td>${k('~')}</td><td>zu instabil</td></tr>
      </table>`,
  },
  {
    id: 'quellen',
    title: 'Zeitquellen und erlaubte Netze',
    html: `
      <p>Unter <strong>Konfiguration → Server</strong> steht eine Liste beliebig vieler Zeitquellen. Jeder Eintrag hat:</p>
      <ul>
        <li><strong>Adresse</strong> – Hostname oder IP (ohne Leerzeichen).</li>
        <li><strong>Typ</strong> – ${k('server')} für einen einzelnen Server, ${k('pool')} für einen DNS-Namen, der mehrere Server liefert.</li>
        <li><strong>iburst</strong> – schnelle Erstsynchronisation beim Start oder nach einem Ausfall. Empfohlen.</li>
        <li><strong>prefer</strong> – bevorzugt diese Quelle, solange sie brauchbar ist. Nur sparsam einsetzen.</li>
        <li><strong>Weitere Optionen</strong> – z. B. ${k('minpoll 4 maxpoll 8')} oder ${k('maxsources 3')} (nur bei pool).</li>
      </ul>
      <p><strong>Mehrere hinzufügen…</strong> legt mehrere Hostnamen auf einmal an, einen pro Zeile (z. B. ntp01 bis ntp03).</p>
      <p><strong>Wie viele Quellen?</strong> Mit nur zwei Quellen kann chrony nicht entscheiden, welche falsch geht. Empfohlen sind mindestens 3, besser 4 unabhängige Quellen.</p>
      <p><strong>Erlaubte Netze</strong> (${k('allow')}): Wer diesen Server abfragen darf. <strong>Leer = niemand</strong> – der Server holt sich nur selbst die Zeit. Für alle IPv4-Clients ${k('0.0.0.0/0')}, zusätzlich ${k('::/0')} für IPv6. Enger gefasst z. B. ${k('10.0.0.0/8')}.</p>
      <p><strong>Speichern & Reload</strong> schreibt die chrony.conf und lädt chrony neu. Das ist kein Neustart; die Synchronisation läuft weiter. Andere Zeilen der chrony.conf (z. B. ${k('driftfile')}, ${k('makestep')}) bleiben unverändert.</p>`,
  },
  {
    id: 'zugriffe',
    title: 'Zugriffe: Clients und Verworfen',
    html: `
      <p>Die Client-Liste stammt aus chrony (${k('chronyc clients')}) und zeigt, welche Hosts den Server per NTP abgefragt haben. Hostnamen werden per Reverse-DNS im Hintergrund aufgelöst und erscheinen nach dem nächsten Aktualisieren.</p>
      <ul>
        <li><strong>Aktiv</strong> – Anfrage in den letzten 15 Minuten.</li>
        <li><strong>Verworfen</strong> – vom Rate-Limit von chrony nicht beantwortete Anfragen. Einzelne sind normal. Viele von einem Client deuten auf zu häufiges Abfragen hin.</li>
        <li><strong>Cmd-Anfragen</strong> – ${k('chronyc')}-Kommandos (z. B. Monitoring), keine Zeitabfragen.</li>
        <li>chrony merkt sich nur eine begrenzte Anzahl Clients (${k('clientloglimit')}) und setzt die Liste bei einem Neustart zurück.</li>
        <li>Hinter NAT oder Proxy sieht chrony nur die Adresse des NAT-Geräts.</li>
      </ul>
      <p>Der Bereich <strong>Web/API-Zugriffs-Log</strong> zeigt Zugriffe auf die WebUI selbst. Anmeldeversuche sind hervorgehoben.</p>`,
  },
  {
    id: 'benachrichtigung',
    title: 'Benachrichtigungen (Mail und Syslog)',
    html: `
      <p>Unter <strong>Konfiguration → Benachrichtigung</strong> legst du fest, wie und wann gemeldet wird. Standardmäßig ist alles ausgeschaltet.</p>
      <p><strong>Was wird geprüft?</strong> Alle 30 Sekunden:</p>
      <table class="help-table">
        <tr><th>Prüfung</th><th>Problem, wenn …</th><th>Stufe</th></tr>
        <tr><td>chrony-Dienst</td><td>der Dienst nicht läuft</td><td>kritisch</td></tr>
        <tr><td>NTP-Synchronisation</td><td>Stratum 0 oder 16, oder keine Quelle mit ${k('*')} oder ${k('+')}</td><td>kritisch</td></tr>
        <tr><td>Zeitquellen</td><td>eine konfigurierte Quelle reach 0 hat (antwortet nicht)</td><td>Warnung</td></tr>
        <tr><td>Zertifikat</td><td>die Restlaufzeit unter der Schwelle liegt (Standard: 30 Tage Warnung, 7 Tage kritisch) oder es abgelaufen ist</td><td>Warnung / kritisch</td></tr>
      </table>
      <p><strong>Karenzzeit:</strong> Ein Problem wird erst gemeldet, wenn es so lange besteht (Standard 3 Minuten). Das verhindert Alarme bei kurzem Flackern, z. B. direkt nach einem Neustart. Währenddessen steht die Prüfung auf „wird beobachtet“.</p>
      <p><strong>Erinnerung:</strong> Solange das Problem besteht, wird es nach der eingestellten Zeit erneut gemeldet (Standard 24 Stunden, 0 = nie). Verschlechtert sich die Stufe (z. B. Warnung → kritisch), kommt sofort eine neue Meldung. Ist das Problem behoben, folgt eine Meldung „Wieder in Ordnung“.</p>
      <p><strong>Sicherheit und Änderungen:</strong> Anmeldungen und Fehlversuche gehen nur an Syslog. Eine <em>Mail</em> gibt es, wenn eine IP 5 Fehlversuche in 10 Minuten erreicht, sowie bei Änderungen an Konfiguration, Benutzern, Passwörtern, AD, Zertifikat und bei Neustarts.</p>
      <p><strong>Mail:</strong> Server, Port, Absender und Empfänger eintragen. Das interne Mail-Gateway nimmt Mails ohne Anmeldung und ohne TLS an. <strong>Syslog:</strong> Server, Port, Protokoll (UDP oder TCP), Facility und Tag. Nachrichten haben das Format RFC 5424, z. B. ${k('[security/config_changed] NTP-Konfiguration geändert — … (von admin)')}.</p>
      <p><strong>Testen:</strong> Erst speichern, dann „Test-Mail senden“ bzw. „Test-Nachricht senden“. Das Ergebnis steht direkt daneben.</p>
      <p>Die <strong>Ereignisliste</strong> unten zeigt die letzten 200 Ereignisse und, ob Mail und Syslog erfolgreich waren. Sie wird bei einem Neustart der WebUI geleert.</p>`,
  },
  {
    id: 'benutzer',
    title: 'Benutzer, Rollen und Active Directory',
    html: `
      <ul>
        <li><strong>lokal</strong> – in der WebUI angelegt, Passwort wird hier gespeichert (mind. 8 Zeichen).</li>
        <li><strong>AD</strong> – Anmeldung über das Active Directory. Das Konto entsteht beim ersten Login, die Rolle ist zunächst ${k('viewer')}, Mitglieder der Admin-Gruppe werden ${k('admin')}.</li>
        <li>Der <strong>letzte aktive Administrator</strong> kann weder gelöscht noch herabgestuft oder deaktiviert werden.</li>
        <li><strong>Sitzungen beenden</strong> meldet einen Benutzer überall ab. Passwortwechsel und Rollenänderung tun das ebenfalls.</li>
      </ul>
      <p><strong>AD einrichten:</strong> Unter Benutzer → AD / LDAP Server-URL(s), Domäne, Base DN und Gruppen eintragen, <em>speichern</em>, dann mit „Verbindung testen“ den kompletten Login ausprobieren und erst danach aktivieren. Lokale Konten bleiben als Rückfall erhalten.</p>
      <p><strong>Eigenes Passwort:</strong> Klick auf den Benutzernamen unten in der Seitenleiste. AD-Konten ändern ihr Passwort im Active Directory.</p>`,
  },
  {
    id: 'zertifikat',
    title: 'Zertifikat (ACME)',
    html: `
      <p>Das Zertifikat für den HTTPS-Zugriff wird per ACME bei der internen CA angefordert (Konfiguration → Zertifikat). Die Prüfung läuft über HTTP-01: Die Domain muss per DNS auf diesen Server zeigen, und Port 80 muss von der CA erreichbar sein.</p>
      <ul>
        <li><strong>Domain (CN)</strong> – Hauptname, in der Regel der FQDN des Servers.</li>
        <li><strong>SANs</strong> – weitere Namen im selben Zertifikat (Kurzname, weitere FQDNs).</li>
        <li>Nach der Ausstellung lädt Nginx automatisch neu.</li>
        <li>Die Laufzeit wird überwacht; ein Ablauf wird gemeldet (siehe Benachrichtigungen).</li>
      </ul>`,
  },
  {
    id: 'fehlersuche',
    title: 'Fehlersuche',
    html: `
      <details class="help-qa"><summary>„NTP nicht synchron“ oder Stratum 0/16</summary>
        <ul><li>Unter <strong>Status</strong> prüfen, ob eine Quelle ${k('*')} oder ${k('+')} hat.</li>
        <li>Alle Quellen auf ${k('?')}: Netz/Firewall zu den Quellen prüfen (UDP Port 123) und ob der Hostname per DNS aufgelöst wird.</li>
        <li>Direkt nach einem Neustart dauert die Synchronisation einige Minuten.</li></ul></details>
      <details class="help-qa"><summary>Eine Zeitquelle steht auf „?“ mit Reach 0</summary>
        <ul><li>Server antwortet nicht: meist <strong>UDP 123 ins Internet gesperrt</strong> (z. B. bei externen Servern wie ptbtime1.ptb.de) oder Hostname nicht auflösbar.</li>
        <li>Interne Server sind erreichbar, externe nicht: entweder Firewall-Freigabe beantragen oder die Quelle entfernen. Nicht erreichbare Quellen lösen sonst dauerhaft eine Warnung aus.</li></ul></details>
      <details class="help-qa"><summary>Meldung „chrony-Dienst ist nicht aktiv“</summary>
        <ul><li>Unter Konfiguration → Dienste den Status prüfen und chrony neu starten.</li>
        <li>Startet er nicht, ist meist die chrony.conf fehlerhaft (Tab chrony.conf prüfen). Auf dem Server hilft ${k('journalctl -u chrony')}.</li></ul></details>
      <details class="help-qa"><summary>Zertifikat-Erneuerung schlägt fehl</summary>
        <ul><li>Domain muss auf diesen Server zeigen, Port 80 muss erreichbar sein.</li>
        <li>Die Ausgabe (Log) unter Konfiguration → Zertifikat zeigt die genaue Meldung der CA.</li></ul></details>
      <details class="help-qa"><summary>Anmeldung funktioniert nicht</summary>
        <ul><li><strong>Ungültige Anmeldedaten</strong>: Benutzername oder Passwort falsch; bei AD-Konten das AD-Passwort verwenden.</li>
        <li><strong>503 / Anmeldeserver nicht erreichbar</strong>: AD-Server nicht erreichbar. Mit einem lokalen Administrator anmelden und unter Benutzer → AD / LDAP „Verbindung testen“ ausführen.</li>
        <li><strong>403</strong>: AD-Konto ist nicht in der erforderlichen Gruppe oder wurde deaktiviert.</li></ul></details>
      <details class="help-qa"><summary>Test-Mail kommt nicht an</summary>
        <ul><li>Die Fehlermeldung steht neben dem Button und in der Ereignisliste.</li>
        <li>Verbindung abgelehnt/Timeout: Server oder Port falsch, oder der Weg zum Mail-Gateway ist gesperrt.</li>
        <li>Absender wird abgelehnt: das Gateway akzeptiert nur bestimmte Absenderadressen.</li>
        <li>Erst speichern, dann testen – der Test nutzt die gespeicherten Einstellungen.</li></ul></details>
      <details class="help-qa"><summary>Syslog-Nachrichten kommen nicht an</summary>
        <ul><li>Bei <strong>UDP</strong> gibt es keine Fehlermeldung, wenn nichts ankommt. Zum Prüfen TCP einstellen: dann erscheint bei einem unerreichbaren Server ein Fehler.</li>
        <li>Am Syslog-Server muss der Empfang für das Protokoll und den Port aktiv sein, und die Firewall muss ihn freigeben.</li></ul></details>`,
  },
  {
    id: 'integration',
    title: 'API, Monitoring und Integration',
    html: `
      <ul>
        <li><strong>Gesundheit</strong>: ${k('/health')} liefert ohne Anmeldung Status, Stratum und Zahl der Quellen (für Monitoring/Checkmk).</li>
        <li><strong>API-Dokumentation</strong>: ${k('/api/docs')} (Swagger). Lesende Endpunkte für Status und Quellen sind öffentlich, Änderungen brauchen Anmeldung und die Rolle admin.</li>
        <li><strong>Checkmk</strong>: Im Repo liegt ein Local-Check (${k('deploy/checkmk/chrony_webui_health')}). Er überwacht den Server unabhängig von den Meldungen der WebUI.</li>
        <li><strong>Server-Konfiguration per API</strong>: ${k('PUT /api/config')} mit der Liste ${k('servers')} (Adresse, Typ, prefer, iburst, options) und ${k('allow')}. Das alte Format mit ${k('primary')} und ${k('fallback')} funktioniert weiterhin.</li>
      </ul>`,
  },
  {
    id: 'tasten',
    title: 'Tastenkürzel',
    html: `
      <table class="help-table">
        <tr><td>${k('F1')} oder ${k('?')}</td><td>Hilfe zur aktuellen Seite ein-/ausblenden (bei „Konfiguration“ und „Benutzer“ passend zum gewählten Tab)</td></tr>
        <tr><td>${k('Esc')}</td><td>Hilfe-Panel oder Fenster „Mein Profil“ schließen</td></tr>
      </table>`,
  },
]
