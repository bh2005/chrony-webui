// Kontextbezogene Hilfe für das Hilfe-Panel (F1 oder ?): je Seite ein Text, in der Konfiguration und
// Benutzerverwaltung zusätzlich je Tab ("/config#notify"). Statischer, eigener Inhalt -> als HTML einbindbar.
// Die ausführliche Referenz (Begriffe, Fehlersuche) steht im Handbuch (/handbuch).

export const helpTexts = {

  '/dashboard': `
<h2>Status</h2>
<p>Zeigt den Zustand des chrony-Dienstes auf einen Blick. Die Seite ist ohne Anmeldung sichtbar und aktualisiert sich automatisch.</p>
<h3>Kennzahlen</h3>
<ul>
  <li><b>Stratum</b> – Abstand zur Referenzuhr (1 = direkt an einer Funk-/Atomuhr). <b>0 oder 16 = nicht synchron.</b></li>
  <li><b>Offset</b> – Abweichung der Systemuhr zur Zeitquelle. Normal sind Mikrosekunden bis wenige Millisekunden.</li>
  <li><b>Quellen online / offline</b> – konfigurierte Zeitquellen, die antworten bzw. nicht antworten.</li>
  <li><b>Unaufgelöst</b> – Quellen, deren Hostname noch nicht per DNS aufgelöst werden konnte.</li>
</ul>
<h3>Zeitquellen-Tabelle</h3>
<table>
  <tr><th>Zeichen</th><th>Bedeutung</th></tr>
  <tr><td><code>*</code></td><td>aktuell als Zeitgeber genutzt</td></tr>
  <tr><td><code>+</code></td><td>brauchbar, wird mit einberechnet</td></tr>
  <tr><td><code>-</code></td><td>erreichbar, aber verworfen (zu ungenau)</td></tr>
  <tr><td><code>?</code></td><td>nicht erreichbar oder noch keine Antwort</td></tr>
  <tr><td><code>x</code></td><td>falsch gehend – weicht von den anderen ab</td></tr>
</table>
<p><b>Reach</b> zeigt die Erfolge der letzten 8 Abfragen (Oktalzahl): <code>377</code> = alle beantwortet, <code>0</code> = keine Antwort.</p>
<hr>
<p class="help-tip">💡 Steht eine Quelle dauerhaft auf <code>?</code> mit Reach 0, ist meist UDP Port 123 gesperrt oder der Hostname nicht auflösbar (typisch bei externen Servern wie ptbtime1.ptb.de).</p>
`,

  '/access': `
<h2>Zugriffe</h2>
<p>Zeigt, welche Clients diesen NTP-Server abfragen und wer auf die WebUI zugreift.</p>
<h3>NTP-Clients</h3>
<ul>
  <li><b>Aktiv</b> – Anfrage in den letzten 15 Minuten.</li>
  <li><b>Hostname</b> – per Reverse-DNS im Hintergrund aufgelöst; erscheint nach dem nächsten Aktualisieren.</li>
  <li><b>Verworfen</b> – vom Rate-Limit nicht beantwortete Anfragen. Viele von einem Client = fragt zu oft ab.</li>
  <li><b>Cmd-Anfragen</b> – <code>chronyc</code>-Kommandos (z. B. Monitoring), keine Zeitabfragen.</li>
</ul>
<p>Spaltenköpfe anklicken sortiert die Liste. <b>CSV exportieren</b> speichert die gefilterte Ansicht.</p>
<h3>Web/API-Zugriffs-Log</h3>
<p>Die letzten 500 Zugriffe auf die WebUI und API. Anmeldeversuche (<code>/auth/login</code>) sind hervorgehoben.</p>
<hr>
<p class="help-tip">💡 Die Client-Liste setzt chrony bei einem Neustart zurück. Hinter NAT sieht der Server nur die Adresse des NAT-Geräts.</p>
`,

  '/config': `
<h2>Konfiguration</h2>
<p>Hier steuerst du den NTP-Server. Wähle oben einen Tab; die Hilfe passt sich dem Tab an.</p>
<ul>
  <li><b>Server</b> – Zeitquellen und erlaubte Netze</li>
  <li><b>chrony.conf</b> – Konfigurationsdatei direkt bearbeiten</li>
  <li><b>Dienste</b> – Status und Neustart von chrony</li>
  <li><b>Zertifikat</b> – HTTPS-Zertifikat per ACME</li>
  <li><b>Benachrichtigung</b> – Mail und Syslog bei Problemen</li>
</ul>
<hr>
<p class="help-tip">💡 Nur Administratoren können ändern. Viewer sehen die Werte, aber die Speichern-Buttons fehlen.</p>
`,

  '/config#servers': `
<h2>Server</h2>
<p>Zeitquellen und erlaubte Netze. <b>Speichern &amp; Reload</b> schreibt die <code>chrony.conf</code> und lädt chrony neu – <b>kein</b> Neustart, die Synchronisation läuft weiter.</p>
<h3>Zeitquellen</h3>
<table>
  <tr><th>Feld</th><th>Bedeutung</th></tr>
  <tr><td>Adresse</td><td>Hostname oder IP, ohne Leerzeichen</td></tr>
  <tr><td>Typ</td><td><code>server</code> = ein Server, <code>pool</code> = DNS-Name mit mehreren Servern</td></tr>
  <tr><td>iburst</td><td>schnelle Erstsynchronisation (empfohlen)</td></tr>
  <tr><td>prefer</td><td>Quelle bevorzugen – sparsam einsetzen</td></tr>
  <tr><td>Weitere Optionen</td><td>z. B. <code>minpoll 4 maxpoll 8</code></td></tr>
  <tr><td>Status</td><td>Live-Zustand aus <code>chronyc sources</code></td></tr>
</table>
<p><b>Mehrere hinzufügen…</b> legt mehrere Hostnamen auf einmal an, einen pro Zeile (z. B. ntp01 bis ntp03).</p>
<h3>Erlaubte Netze (allow)</h3>
<ul>
  <li><b>Leer = niemand</b> darf den Server abfragen (reiner Client).</li>
  <li>Alle IPv4-Clients: <code>0.0.0.0/0</code>, zusätzlich IPv6: <code>::/0</code>.</li>
  <li>Enger gefasst z. B. <code>10.0.0.0/8</code>.</li>
</ul>
<hr>
<p class="help-tip">💡 Mit weniger als 3 Quellen kann chrony einen falsch gehenden Server nicht erkennen. Besser 3–4 unabhängige Quellen.</p>
`,

  '/config#raw': `
<h2>chrony.conf</h2>
<p>Die Konfigurationsdatei direkt bearbeiten. <b>Speichern &amp; Reload</b> schreibt sie und lädt chrony neu.</p>
<ul>
  <li>Ein Fehler hier kann chrony am Start hindern.</li>
  <li>Server und erlaubte Netze pflegst du sicherer im Tab <b>Server</b>; dort werden Eingaben geprüft.</li>
  <li>Jede manuelle Änderung wird als Ereignis protokolliert (Syslog/Mail, falls eingerichtet).</li>
</ul>
<hr>
<p class="help-tip">💡 Bei Problemen nach einer Änderung hilft auf dem Server <code>journalctl -u chrony</code>.</p>
`,

  '/config#services': `
<h2>Dienste</h2>
<p>Zeigt, ob der systemd-Dienst <code>chrony</code> läuft, und erlaubt einen Neustart.</p>
<ul>
  <li><b>Neustart</b> unterbricht die Synchronisation kurz. Für Konfigurationsänderungen reicht der Reload beim Speichern.</li>
  <li>Läuft der Dienst nicht, erhält der Server keine Zeit mehr und kann keine Clients bedienen.</li>
  <li>Ein gestoppter Dienst löst – wenn eingerichtet – eine kritische Benachrichtigung aus.</li>
</ul>
<hr>
<p class="help-tip">💡 Startet chrony nicht wieder, ist meist die <code>chrony.conf</code> fehlerhaft.</p>
`,

  '/config#cert': `
<h2>Zertifikat</h2>
<p>HTTPS-Zertifikat für diese WebUI, ausgestellt per ACME von der internen CA.</p>
<table>
  <tr><th>Feld</th><th>Bedeutung</th></tr>
  <tr><td>Domain (CN)</td><td>Hauptname, in der Regel der FQDN des Servers</td></tr>
  <tr><td>SANs</td><td>weitere Namen im selben Zertifikat, kommagetrennt</td></tr>
  <tr><td>E-Mail</td><td>Kontakt für die ACME-Registrierung (optional)</td></tr>
</table>
<h3>Voraussetzungen</h3>
<ul>
  <li>Die Domain zeigt per DNS auf diesen Server.</li>
  <li>Port 80 ist für die CA erreichbar (Prüfung per HTTP-01).</li>
  <li>Nach der Ausstellung lädt Nginx automatisch neu.</li>
</ul>
<hr>
<p class="help-tip">💡 Die Restlaufzeit wird überwacht: 30 Tage Warnung, 7 Tage kritisch (einstellbar im Tab Benachrichtigung).</p>
`,

  '/config#notify': `
<h2>Benachrichtigung</h2>
<p>Legt fest, wie und wann die WebUI Probleme meldet. Standardmäßig ist alles aus.</p>
<h3>So richtest du es ein</h3>
<ul>
  <li>Mail und/oder Syslog ausfüllen und <b>Speichern</b>.</li>
  <li>Mit <b>Test-Mail</b> bzw. <b>Test-Nachricht</b> prüfen (der Test nutzt die gespeicherten Werte).</li>
  <li>Kanal aktivieren und erneut speichern.</li>
</ul>
<h3>Was wird geprüft (alle 30 s)</h3>
<table>
  <tr><th>Prüfung</th><th>Stufe</th></tr>
  <tr><td>chrony-Dienst läuft nicht</td><td>kritisch</td></tr>
  <tr><td>NTP nicht synchron (Stratum 0/16, keine nutzbare Quelle)</td><td>kritisch</td></tr>
  <tr><td>Zeitquelle nicht erreichbar (reach 0)</td><td>Warnung</td></tr>
  <tr><td>Zertifikat läuft ab</td><td>Warnung / kritisch</td></tr>
</table>
<h3>Ablauf einer Meldung</h3>
<ul>
  <li><b>Karenzzeit</b> – ein Problem muss so lange bestehen, bevor gemeldet wird (Standard 3 min). Dann steht es auf „wird beobachtet“.</li>
  <li><b>Erinnerung</b> – wiederholt die Meldung, solange das Problem besteht (Standard 24 h, 0 = nie).</li>
  <li><b>Wieder in Ordnung</b> – Meldung, sobald es behoben ist.</li>
  <li>Verschlechtert sich die Stufe, kommt sofort eine neue Meldung.</li>
</ul>
<h3>Sicherheit und Änderungen</h3>
<p>Anmeldungen und Fehlversuche gehen nur an Syslog. Eine Mail gibt es ab 5 Fehlversuchen einer IP in 10 Minuten und bei Änderungen an Konfiguration, Benutzern, AD, Zertifikat sowie bei Neustarts.</p>
<hr>
<p class="help-tip">💡 Bei <b>UDP</b> meldet Syslog keinen Fehler, wenn nichts ankommt. Zum Prüfen kurz auf TCP stellen.</p>
`,

  '/users': `
<h2>Benutzerverwaltung</h2>
<p>Nur für Administratoren. Hier verwaltest du Benutzer und die Anbindung ans Active Directory.</p>
<h3>Benutzer</h3>
<ul>
  <li><b>lokal</b> – in der WebUI angelegt, Passwort mindestens 8 Zeichen.</li>
  <li><b>AD</b> – Konto entsteht beim ersten Login, zunächst als <code>viewer</code>.</li>
  <li><b>Rolle</b> – <code>admin</code> darf alles ändern, <code>viewer</code> nur ansehen.</li>
  <li><b>Aktiv</b> – deaktivierte Benutzer können sich nicht anmelden.</li>
</ul>
<h3>Aktionen</h3>
<ul>
  <li><b>Passwort setzen</b> – neues Passwort für ein lokales Konto; beendet dessen Sitzungen.</li>
  <li><b>Sitzungen beenden</b> – meldet den Benutzer überall ab.</li>
  <li><b>Löschen</b> – entfernt das Konto endgültig.</li>
</ul>
<hr>
<p class="help-tip">💡 Der letzte aktive Administrator kann weder gelöscht noch herabgestuft oder deaktiviert werden.</p>
`,

  '/users#ldap': `
<h2>AD / LDAP</h2>
<p>Ermöglicht die Anmeldung mit AD-Konten. Lokale Konten bleiben als Rückfall erhalten.</p>
<h3>Einrichten</h3>
<ul>
  <li>Server-URL(s), Domäne, Base DN und Gruppen eintragen.</li>
  <li><b>Speichern</b> – erst danach testen.</li>
  <li><b>Verbindung testen</b> mit einem AD-Konto: spielt Bind, Suche und Gruppen durch, ohne einen Benutzer anzulegen.</li>
  <li>Erst danach <b>aktiviert</b> anhaken und erneut speichern.</li>
</ul>
<h3>Wichtige Felder</h3>
<ul>
  <li><b>Server-URL(s)</b> – mehrere durch Leerzeichen trennen, <code>ldaps://</code> bevorzugen.</li>
  <li><b>Pflichtgruppe</b> – leer = alle AD-Konten dürfen sich anmelden.</li>
  <li><b>Admin-Gruppe</b> – Mitglieder werden <code>admin</code>, alle anderen <code>viewer</code>.</li>
</ul>
<hr>
<p class="help-tip">💡 Meldung „Anmeldeserver nicht erreichbar“ (503): AD-Server oder Netzweg prüfen. Mit einem lokalen Administrator anmelden.</p>
`,

  '/handbuch': `
<h2>Handbuch</h2>
<p>Die ausführliche Referenz zur WebUI.</p>
<ul>
  <li>Links wählst du ein Kapitel, oben suchst du im ganzen Text.</li>
  <li>Das Kapitel <b>Fehlersuche</b> enthält aufklappbare Fragen zu den häufigsten Problemen.</li>
  <li>Das Kapitel <b>Benachrichtigungen</b> beschreibt alle Prüfungen und den Ablauf einer Meldung.</li>
</ul>
<hr>
<p class="help-tip">💡 Für schnelle Hilfe zur aktuellen Seite: <b>F1</b> oder <b>?</b>.</p>
`,
}

/** Hilfetext für Pfad und optionalen Kontext (Tab). Reihenfolge: "/pfad#tab" -> "/pfad" -> Hinweis. */
export function getHelp(path, ctx = '') {
  const base = '/' + (path || '').split('/')[1]
  if (ctx && helpTexts[`${base}#${ctx}`]) return helpTexts[`${base}#${ctx}`]
  if (helpTexts[base]) return helpTexts[base]
  return '<h2>Hilfe</h2><p>Für diese Seite ist noch kein Hilfetext vorhanden.</p>'
}
