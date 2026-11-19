<template>
  <div class="space-y-5 max-w-3xl">
    <h1 class="text-xl font-bold text-slate-800 dark:text-slate-100">Konfiguration</h1>

    <!-- Tabs -->
    <div class="flex gap-1 bg-slate-100 dark:bg-slate-800 rounded-xl p-1 w-fit">
      <button v-for="tab in tabs" :key="tab.id" @click="activeTab = tab.id"
        class="px-4 py-1.5 text-sm font-medium rounded-lg transition-colors"
        :class="activeTab === tab.id
          ? 'bg-white dark:bg-slate-700 text-slate-800 dark:text-slate-100 shadow-sm'
          : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200'">
        {{ tab.label }}
      </button>
    </div>

    <!-- Tab: Server -->
    <div v-if="activeTab === 'servers'" class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-6 shadow-sm space-y-6">

      <div>
        <div class="flex items-center justify-between mb-3 gap-3 flex-wrap">
          <div>
            <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">NTP-Server (Zeitquellen) <HelpHint text="Zeitquellen, von denen dieser Server seine Uhrzeit bezieht. Jeder Eintrag wird als server- oder pool-Zeile in die chrony.conf geschrieben und beim Speichern per Reload übernommen." /></h2>
            <p class="text-xs text-slate-400 dark:text-slate-500 mt-0.5">
              Beliebig viele Quellen, z.&nbsp;B. ntp01&ndash;ntp03. <code class="text-ks-600 dark:text-ks-300 font-mono">prefer</code> bevorzugt eine Quelle,
              ohne Haken entscheidet chrony nach Qualit&auml;t.
            </p>
          </div>
          <div class="flex items-center gap-4">
            <button @click="bulkOpen = !bulkOpen"
              class="text-xs text-slate-500 dark:text-slate-400 hover:text-slate-700 font-medium transition-colors">
              Mehrere hinzuf&uuml;gen&hellip;
            </button>
            <button @click="addServer()"
              class="text-xs text-ks-600 dark:text-ks-400 hover:text-ks-800 font-medium flex items-center gap-1">
              <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/>
              </svg>Hinzuf&uuml;gen
            </button>
          </div>
        </div>

        <!-- Mehrere auf einmal -->
        <div v-if="bulkOpen" class="mb-3 bg-slate-50 dark:bg-slate-700/40 border border-slate-200 dark:border-slate-600 rounded-lg p-3 space-y-2">
          <label class="block text-xs text-slate-500 dark:text-slate-400">
            Adressen oder Hostnamen &mdash; eine pro Zeile (oder durch Leerzeichen/Komma getrennt). Alle werden mit <code class="font-mono">iburst</code> angelegt.
          </label>
          <textarea v-model="bulkText" rows="3" spellcheck="false" placeholder="ntp01.example.com&#10;ntp02.example.com&#10;ntp03.example.com"
            class="w-full bg-white dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-2 text-sm font-mono text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500"></textarea>
          <div class="flex items-center gap-3">
            <button @click="addBulk"
              class="bg-ks-600 hover:bg-ks-700 text-white text-xs font-medium px-3 py-1.5 rounded-lg transition-colors">&Uuml;bernehmen</button>
            <button @click="bulkOpen = false; bulkText = ''" class="text-xs text-slate-400 hover:text-slate-600">Abbrechen</button>
            <span v-if="bulkMsg" class="text-xs text-amber-600 dark:text-amber-400">{{ bulkMsg }}</span>
          </div>
        </div>

        <div v-if="servers.length" class="overflow-x-auto">
          <table class="w-full text-sm">
            <thead class="text-[11px] text-slate-400 uppercase tracking-wide">
              <tr>
                <th class="text-left font-medium pb-1.5 pr-2">Adresse <HelpHint placement="bottom" text="Hostname oder IP der Zeitquelle, z. B. ptbtime1.ptb.de oder 192.168.1.10. Keine Leerzeichen." /></th>
                <th class="text-left font-medium pb-1.5 pr-2">Typ <HelpHint placement="bottom" text="server = ein einzelner Server. pool = ein DNS-Name, der mehrere Server liefert (z. B. pool.ntp.org); chrony verwaltet die Adressen dann selbst." /></th>
                <th class="text-center font-medium pb-1.5 px-2">iburst <HelpHint placement="bottom" text="Schickt beim Start oder nach einem Ausfall kurz mehrere Anfragen hintereinander. Die Synchronisation klappt dadurch in Sekunden statt Minuten. Empfohlen." /></th>
                <th class="text-center font-medium pb-1.5 px-2">prefer <HelpHint placement="bottom" text="Bevorzugte Quelle: chrony nutzt sie, solange sie brauchbar ist. Nur wenige Quellen bevorzugen, z. B. die interne Referenz. Ohne Haken wählt chrony nach Qualität." /></th>
                <th class="text-left font-medium pb-1.5 pr-2">Weitere Optionen <HelpHint placement="bottom" text="Zusätzliche chrony-Optionen, z. B. minpoll 4 maxpoll 8 (Abfrageintervall) oder maxsources 3 (nur bei pool). Erlaubt sind Buchstaben, Zahlen und . _ = : -" /></th>
                <th class="text-left font-medium pb-1.5 pr-2">Status <HelpHint placement="bottom" text="Live-Zustand aus chronyc sources. * aktuell genutzt, + brauchbar, - verworfen, ? nicht erreichbar, x falsch gehend. St. = Stratum, reach = Erfolg der letzten 8 Abfragen (377 = alle)." /></th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(srv, i) in servers" :key="i" class="align-middle">
                <td class="py-1 pr-2">
                  <input v-model="srv.address" type="text" placeholder="ntp01.example.com"
                    class="w-full min-w-[12rem] bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-2 text-sm font-mono text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors" />
                </td>
                <td class="py-1 pr-2">
                  <select v-model="srv.type"
                    class="bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-2 py-2 text-sm text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500">
                    <option value="server">server</option>
                    <option value="pool">pool</option>
                  </select>
                </td>
                <td class="py-1 px-2 text-center"><input v-model="srv.iburst" type="checkbox" class="rounded border-slate-300 text-ks-600 focus:ring-ks-500" /></td>
                <td class="py-1 px-2 text-center"><input v-model="srv.prefer" type="checkbox" class="rounded border-slate-300 text-ks-600 focus:ring-ks-500" /></td>
                <td class="py-1 pr-2">
                  <input v-model="srv.options" type="text" placeholder="minpoll 4 maxpoll 8"
                    class="w-full min-w-[9rem] bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-2 text-sm font-mono text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors" />
                </td>
                <td class="py-1 pr-2 whitespace-nowrap">
                  <span v-if="sourceInfo(srv.address)" class="text-xs font-mono" :class="sourceInfo(srv.address).cls"
                    :title="sourceInfo(srv.address).title">{{ sourceInfo(srv.address).label }}</span>
                  <span v-else class="text-xs text-slate-300 dark:text-slate-600">&mdash;</span>
                </td>
                <td class="py-1 text-right">
                  <button @click="servers.splice(i,1)" class="px-2 text-slate-300 hover:text-red-500 transition-colors" title="Entfernen">
                    <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
                    </svg>
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="text-xs text-slate-400 italic">Keine Server konfiguriert</p>

        <p v-if="servers.length > 0 && servers.length < 3" class="mt-3 text-xs text-amber-600 dark:text-amber-400">
          Mit weniger als 3 Quellen kann chrony einen falsch gehenden Server nicht erkennen &mdash; empfohlen sind mindestens 3 (besser 4).
        </p>
        <p class="mt-2 text-[11px] text-slate-400 dark:text-slate-500">
          Status aus <code class="font-mono">chronyc sources</code>: <span class="font-mono">*</span> aktuell genutzt &middot; <span class="font-mono">+</span> brauchbar &middot;
          <span class="font-mono">-</span> verworfen &middot; <span class="font-mono">?</span> nicht erreichbar &middot; <span class="font-mono">x</span> falsch gehend. Neue Eintr&auml;ge erscheinen erst nach dem Speichern.
        </p>
      </div>

      <hr class="border-slate-100 dark:border-slate-700"/>

      <div>
        <div class="flex items-center justify-between mb-3">
          <div>
            <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">Erlaubte Netze (NTP-Server-Zugriff) <HelpHint text="Netze in CIDR-Schreibweise, z. B. 10.0.0.0/8 oder 192.168.1.0/24. Einträge werden als allow-Zeilen geschrieben. Bei einer Änderung greift sie nach dem Reload sofort." /></h2>
            <p class="text-xs text-slate-400 dark:text-slate-500 mt-0.5">
              <code class="text-ks-600 dark:text-ks-300 font-mono">allow</code> &mdash; welche Clients d&uuml;rfen diesen Server als NTP-Quelle nutzen.
              <strong>Leer = niemand</strong> (reiner Client-Modus, keine Anfragen werden beantwortet).
              F&uuml;r <strong>alle</strong> Clients: <code class="font-mono">0.0.0.0/0</code> (IPv4) und ggf. <code class="font-mono">::/0</code> (IPv6).
            </p>
          </div>
          <button @click="allow.push('')"
            class="text-xs text-ks-600 dark:text-ks-400 hover:text-ks-800 font-medium flex items-center gap-1">
            <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/>
            </svg>Hinzuf&uuml;gen
          </button>
        </div>
        <div class="space-y-2">
          <div v-for="(_, i) in allow" :key="'a'+i" class="flex gap-2">
            <input v-model="allow[i]" type="text" placeholder="10.0.0.0/8"
              class="flex-1 bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-2 text-sm font-mono text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors" />
            <button @click="allow.splice(i,1)" class="px-2 text-slate-300 hover:text-red-500 transition-colors">
              <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
              </svg>
            </button>
          </div>
          <p v-if="allow.length === 0" class="text-xs text-slate-400 italic">Keine &mdash; Server beantwortet keine NTP-Anfragen anderer Hosts (nur Client)</p>
        </div>
      </div>

      <div class="flex items-center gap-3 pt-1">
        <button @click="saveServers" :disabled="savingServers"
          title="Schreibt die Server und erlaubten Netze in die chrony.conf und lädt chrony neu (kein Neustart)"
          class="bg-ks-600 hover:bg-ks-700 disabled:opacity-50 text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors shadow-sm">
          {{ savingServers ? 'Speichern…' : 'Speichern & Reload' }}
        </button>
        <button @click="loadServers" class="text-sm text-slate-400 hover:text-slate-600 transition-colors">Zur&uuml;cksetzen</button>
        <span v-if="serversSaved" class="text-sm text-green-500 font-medium">&check; Gespeichert</span>
        <span v-if="serversError" class="text-sm text-red-500">{{ serversError }}</span>
      </div>
    </div>

    <!-- Tab: chrony.conf -->
    <div v-if="activeTab === 'raw'" class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl shadow-sm overflow-hidden">
      <div class="px-4 py-3 border-b border-slate-100 dark:border-slate-700 flex items-center justify-between">
        <div>
          <span class="text-sm font-semibold text-slate-700 dark:text-slate-200">chrony.conf <HelpHint text="Direktes Bearbeiten der Konfigurationsdatei. Ein Fehler hier kann chrony am Start hindern. Die Änderung wird mit Reload übernommen. Server und Netze lassen sich sicherer im Tab Server pflegen." /></span>
          <span class="ml-2 text-xs text-slate-400 font-mono">/etc/chrony/chrony.conf</span>
        </div>
        <button @click="loadRaw" class="text-xs text-slate-400 hover:text-slate-600 transition-colors">↻ Neu laden</button>
      </div>
      <textarea v-model="rawConf"
        spellcheck="false"
        class="w-full h-96 bg-slate-950 text-green-400 font-mono text-sm p-4 resize-y focus:outline-none border-0"
        placeholder="Lade…"
      ></textarea>
      <div class="px-4 py-3 border-t border-slate-100 dark:border-slate-700 flex items-center gap-3">
        <button @click="saveRaw" :disabled="savingRaw"
          class="bg-ks-600 hover:bg-ks-700 disabled:opacity-50 text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors shadow-sm">
          {{ savingRaw ? 'Speichern…' : 'Speichern & Reload' }}
        </button>
        <span v-if="rawSaved"  class="text-sm text-green-500 font-medium">✓ Gespeichert</span>
        <span v-if="rawError"  class="text-sm text-red-500">{{ rawError }}</span>
      </div>
    </div>

    <!-- Tab: Dienste -->
    <div v-if="activeTab === 'services'" class="space-y-4">

      <!-- Service-Status Card -->
      <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-5 shadow-sm">
        <div class="flex items-center justify-between mb-4">
          <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">chrony Dienst <HelpHint text="Status des systemd-Dienstes chrony. Ein Neustart unterbricht die Synchronisation kurz. Für Konfigurationsänderungen reicht meist der Reload beim Speichern." /></h2>
          <button @click="loadServiceStatus" class="text-xs text-slate-400 hover:text-slate-600 transition-colors">↻ Aktualisieren</button>
        </div>

        <div v-if="svcStatus" class="flex items-center gap-3 mb-4">
          <span :class="svcStatus.active ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400' : 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'"
            class="text-xs font-bold px-2.5 py-1 rounded-full uppercase tracking-wide">
            {{ svcStatus.status }}
          </span>
          <span v-if="svcStatus.since" class="text-xs text-slate-400">seit {{ svcStatus.since }}</span>
        </div>

        <div v-if="svcStatus?.detail"
          class="bg-slate-950 text-slate-300 font-mono text-xs p-3 rounded-lg overflow-x-auto whitespace-pre max-h-40 overflow-y-auto mb-4">{{ svcStatus.detail }}</div>

        <div class="flex gap-3">
          <button @click="restart" :disabled="restarting"
            class="flex items-center gap-2 bg-ks-600 hover:bg-ks-700 disabled:opacity-50 text-white text-sm font-medium px-4 py-2 rounded-lg transition-colors shadow-sm">
            <svg :class="restarting && 'animate-spin'" class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/>
            </svg>
            {{ restarting ? 'Neustart…' : 'chrony neu starten' }}
          </button>
          <span v-if="restartMsg" class="text-sm" :class="restartOk ? 'text-green-500' : 'text-red-500'">
            {{ restartMsg }}
          </span>
        </div>
      </div>

      <div class="bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800/40 rounded-xl p-4 text-sm text-amber-700 dark:text-amber-300">
        <strong>Hinweis:</strong> Ein Neustart von chrony unterbricht kurzzeitig die NTP-Synchronisation.
      </div>
    </div>

    <!-- Tab: Benachrichtigung -->
    <NotifyTab v-if="activeTab === 'notify'" />

    <!-- Tab: Zertifikat -->
    <div v-if="activeTab === 'cert'" class="space-y-4">

      <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-5 shadow-sm">
        <div class="flex items-center justify-between mb-4">
          <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">TLS-Zertifikat (ACME · interne step-CA) <HelpHint text="Zertifikat für den HTTPS-Zugriff auf diese WebUI. Wird per ACME bei der internen CA angefordert und erneuert; nach der Ausstellung lädt Nginx neu." /></h2>
          <button @click="loadCertStatus" class="text-xs text-slate-400 hover:text-slate-600 transition-colors">↻ Aktualisieren</button>
        </div>

        <div v-if="cert" class="space-y-3">
          <div class="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
            <span class="text-slate-400">CA-URL</span>
            <span class="font-mono text-xs break-all text-slate-700 dark:text-slate-300">{{ cert.ca_url }}</span>

            <template v-if="cert.cert_exists">
              <span class="text-slate-400">Domain</span>
              <span class="font-mono text-slate-700 dark:text-slate-200">{{ cert.domain }}</span>

              <span class="text-slate-400">Aussteller</span>
              <span class="font-mono text-xs break-all text-slate-700 dark:text-slate-300">{{ cert.issuer }}</span>

              <span class="text-slate-400">Gültig bis</span>
              <span class="flex items-center gap-2">
                <span class="font-mono text-slate-700 dark:text-slate-200">{{ cert.not_after }}</span>
                <span v-if="cert.days_remaining !== null" :class="certBadgeClass"
                  class="text-xs font-bold px-2 py-0.5 rounded-full">
                  {{ cert.days_remaining >= 0 ? `noch ${cert.days_remaining} Tage` : 'abgelaufen' }}
                </span>
              </span>
            </template>
          </div>

          <p v-if="!cert.cert_exists" class="text-sm text-slate-400 italic">Noch kein Zertifikat ausgestellt.</p>
          <p v-if="!cert.acme_sh_available" class="text-xs text-amber-600 dark:text-amber-400">
            acme.sh wurde auf dem Server nicht gefunden — Setup-Script (01-setup-acme-client.sh) ausführen.
          </p>
        </div>
      </div>

      <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-6 shadow-sm space-y-4 max-w-lg">
        <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">Zertifikat anfordern / erneuern</h2>

        <div class="space-y-3">
          <div>
            <label class="block text-xs font-medium text-slate-400 uppercase tracking-wide mb-1.5">Domain (CN) <HelpHint text="Hauptname des Zertifikats, in der Regel der FQDN dieses Servers. Er muss per DNS auf diesen Host zeigen, weil ACME HTTP-01 darüber prüft." /></label>
            <input v-model="certDomain" type="text" placeholder="ntp01.example.com"
              class="w-full bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-2 text-sm font-mono text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors" />
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-400 uppercase tracking-wide mb-1.5">Zusätzliche SANs (kommagetrennt, optional) <HelpHint text="Weitere Namen im selben Zertifikat, z. B. Kurzname oder zusätzliche FQDNs. Clients, die den Server unter diesen Namen aufrufen, bekommen dann keine Zertifikatswarnung." /></label>
            <input v-model="certSans" type="text" placeholder="ntp01, ntp01.example.com"
              class="w-full bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-2 text-sm font-mono text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors" />
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-400 uppercase tracking-wide mb-1.5">Account-E-Mail (optional, für Registrierung) <HelpHint text="Kontaktadresse für die ACME-Registrierung bei der internen CA. Optional, wird nur beim ersten Mal gebraucht." /></label>
            <input v-model="certEmail" type="text" placeholder="admin@example.com"
              class="w-full bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-2 text-sm font-mono text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors" />
          </div>
        </div>

        <div class="flex items-center gap-3 pt-1 flex-wrap">
          <button @click="issueCert" :disabled="certBusy || !certDomain.trim()"
            class="bg-ks-600 hover:bg-ks-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors shadow-sm">
            {{ certIssuing ? 'Fordere an…' : 'Zertifikat anfordern' }}
          </button>
          <button @click="renewCert" :disabled="certBusy || !cert?.cert_exists"
            class="bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 disabled:opacity-50 disabled:cursor-not-allowed text-slate-700 dark:text-slate-200 text-sm font-medium px-5 py-2 rounded-lg transition-colors">
            {{ certRenewing ? 'Erneuere…' : 'Jetzt erneuern' }}
          </button>
        </div>
        <p v-if="certError" class="text-sm text-red-500">{{ certError }}</p>
        <p v-if="certOk" class="text-sm text-green-500 font-medium">✓ Erfolgreich — Nginx wurde neu geladen</p>
      </div>

      <div v-if="certLog" class="bg-slate-950 text-slate-300 font-mono text-xs p-4 rounded-xl overflow-x-auto whitespace-pre-wrap max-h-64 overflow-y-auto">{{ certLog }}</div>

      <div class="bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800/40 rounded-xl p-4 text-sm text-amber-700 dark:text-amber-300">
        <strong>Hinweis:</strong> Ausstellung erfolgt per ACME HTTP-01 über das bereits laufende Nginx (Webroot-Modus),
        ohne den Webserver zu stoppen. Voraussetzung ist ein installierter und bei der internen CA registrierter
        <code class="font-mono">acme.sh</code>-Client (siehe <code class="font-mono">Scripts/acme/01-setup-acme-client.sh</code>).
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { helpContext } from '../content/helpContext.js'
import { api } from '../api.js'
import HelpHint from '../components/HelpHint.vue'
import NotifyTab from '../components/NotifyTab.vue'

const activeTab = ref('servers')
watch(activeTab, t => { helpContext.value = t }, { immediate: true })     // Hilfe-Panel zeigt den Text zum Tab
onUnmounted(() => { helpContext.value = '' })
const tabs = [
  { id: 'servers',   label: 'Server' },
  { id: 'raw',       label: 'chrony.conf' },
  { id: 'services',  label: 'Dienste' },
  { id: 'cert',      label: 'Zertifikat' },
  { id: 'notify',    label: 'Benachrichtigung' },
]

// --- Server Tab ---
const servers      = ref([])          // [{ address, type, prefer, iburst, options }]
const allow        = ref([])
const sources      = ref([])          // chronyc sources (Live-Status je Server)
const savingServers = ref(false)
const serversSaved  = ref(false)
const serversError  = ref('')
const bulkOpen = ref(false)
const bulkText = ref('')
const bulkMsg  = ref('')

function newServer(address = '') {
  return { address, type: 'server', prefer: false, iburst: true, options: '' }
}
function addServer() { servers.value.push(newServer()) }

function addBulk() {
  bulkMsg.value = ''
  const have = new Set(servers.value.map(s => s.address.trim().toLowerCase()))
  const names = bulkText.value.split(/[\s,;]+/).map(s => s.trim()).filter(Boolean)
  let added = 0, skipped = 0
  for (const n of names) {
    if (have.has(n.toLowerCase())) { skipped++; continue }
    have.add(n.toLowerCase()); servers.value.push(newServer(n)); added++
  }
  if (skipped) bulkMsg.value = `${skipped} bereits vorhanden, übersprungen`
  if (added) { bulkText.value = ''; if (!skipped) bulkOpen.value = false }
}

const STATE_INFO = {
  '*': { cls: 'text-green-600 dark:text-green-400', text: 'aktiv genutzt' },
  '+': { cls: 'text-green-600 dark:text-green-400', text: 'brauchbar' },
  '-': { cls: 'text-slate-400',                     text: 'verworfen (zu ungenau)' },
  '?': { cls: 'text-red-500',                       text: 'nicht erreichbar' },
  'x': { cls: 'text-red-500',                       text: 'falsch gehend (falseticker)' },
  '~': { cls: 'text-amber-500',                     text: 'zu instabil' },
}
function sourceInfo(address) {
  const a = (address || '').trim().toLowerCase()
  const src = sources.value.find(s => s.name.toLowerCase() === a)
  if (!src) return null
  const st = STATE_INFO[src.state] || { cls: 'text-slate-400', text: src.state }
  return {
    cls: st.cls,
    label: `${src.state} St.${src.stratum} · reach ${src.reach}`,
    title: `${st.text} — letzter Offset ${src.last_sample_offset}`,
  }
}

async function loadServers() {
  serversError.value = ''
  try {
    const cfg = await api.getConfig()
    // Neues Backend liefert "servers"; ältere Stände nur primary/fallback
    servers.value = cfg.servers
      ? cfg.servers.map(s => ({ ...s }))
      : [
          ...cfg.primary.map(s  => ({ address: s.address, type: s.type || 'server', prefer: true,  iburst: true, options: '' })),
          ...cfg.fallback.map(s => ({ address: s.address, type: s.type || 'server', prefer: false, iburst: true, options: '' })),
        ]
    allow.value = cfg.allow || []
  } catch { serversError.value = 'Laden fehlgeschlagen' }
  try { sources.value = await api.sources() } catch { sources.value = [] }
}

async function saveServers() {
  serversError.value = ''; serversSaved.value = false; savingServers.value = true
  try {
    await api.putConfig({
      servers: servers.value
        .map(s => ({ ...s, address: s.address.trim(), options: (s.options || '').trim() }))
        .filter(s => s.address),
      allow:   allow.value.map(s => s.trim()).filter(Boolean),
    })
    serversSaved.value = true
    setTimeout(() => serversSaved.value = false, 3000)
    await loadServers()
  } catch (e) {
    serversError.value = e.response?.data?.detail || 'Fehler'
  } finally { savingServers.value = false }
}

// --- Raw Tab ---
const rawConf   = ref('')
const savingRaw = ref(false)
const rawSaved  = ref(false)
const rawError  = ref('')

async function loadRaw() {
  rawError.value = ''
  try {
    const r = await api.getRawConf()
    rawConf.value = r.content
  } catch { rawError.value = 'Laden fehlgeschlagen' }
}

async function saveRaw() {
  rawError.value = ''; rawSaved.value = false; savingRaw.value = true
  try {
    await api.putRawConf(rawConf.value)
    rawSaved.value = true
    setTimeout(() => rawSaved.value = false, 3000)
  } catch (e) {
    rawError.value = e.response?.data?.detail || 'Fehler'
  } finally { savingRaw.value = false }
}

// --- Service Tab ---
const svcStatus  = ref(null)
const restarting = ref(false)
const restartMsg = ref('')
const restartOk  = ref(false)

async function loadServiceStatus() {
  try { svcStatus.value = await api.serviceStatus() }
  catch { svcStatus.value = { active: false, status: 'error', detail: '' } }
}

async function restart() {
  restarting.value = true; restartMsg.value = ''
  try {
    const r = await api.serviceRestart()
    restartOk.value = true
    restartMsg.value = r.message || '✓ Neugestartet'
    setTimeout(() => { restartMsg.value = ''; loadServiceStatus() }, 2000)
  } catch (e) {
    restartOk.value = false
    restartMsg.value = e.response?.data?.detail || 'Neustart fehlgeschlagen'
  } finally { restarting.value = false }
}

// --- Zertifikat Tab ---
const cert          = ref(null)
const certDomain    = ref('')
const certSans      = ref('')
const certEmail     = ref('')
const certIssuing   = ref(false)
const certRenewing  = ref(false)
const certOk        = ref(false)
const certError     = ref('')
const certLog       = ref('')
const certBusy      = computed(() => certIssuing.value || certRenewing.value)

const certBadgeClass = computed(() => {
  const d = cert.value?.days_remaining
  if (d === null || d === undefined) return ''
  if (d < 0)  return 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'
  if (d <= 7) return 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'
  if (d <= 30) return 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400'
  return 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400'
})

async function loadCertStatus() {
  try {
    cert.value = await api.certStatus()
    if (cert.value?.domain) certDomain.value = cert.value.domain
  } catch { cert.value = null }
}

async function issueCert() {
  certError.value = ''; certOk.value = false; certLog.value = ''; certIssuing.value = true
  try {
    const r = await api.certIssue({
      domain: certDomain.value.trim(),
      sans:   certSans.value.split(',').map(s => s.trim()).filter(Boolean),
      email:  certEmail.value.trim() || null,
    })
    certOk.value = true
    certLog.value = r.log || ''
    await loadCertStatus()
  } catch (e) {
    certError.value = e.response?.data?.detail || 'Zertifikat-Anforderung fehlgeschlagen'
    certLog.value = e.response?.data?.detail || ''
  } finally { certIssuing.value = false }
}

async function renewCert() {
  certError.value = ''; certOk.value = false; certLog.value = ''; certRenewing.value = true
  try {
    const r = await api.certRenew()
    certOk.value = true
    certLog.value = r.log || ''
    await loadCertStatus()
  } catch (e) {
    certError.value = e.response?.data?.detail || 'Erneuerung fehlgeschlagen'
    certLog.value = e.response?.data?.detail || ''
  } finally { certRenewing.value = false }
}

onMounted(() => {
  loadServers()
  loadRaw()
  loadServiceStatus()
  loadCertStatus()
})
</script>
