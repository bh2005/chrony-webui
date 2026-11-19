<template>
  <div class="space-y-4">

    <!-- Aktueller Zustand der Prüfungen -->
    <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-5 shadow-sm">
      <div class="flex items-center justify-between mb-3">
        <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">
          Aktuelle Prüfungen
          <HelpHint text="Alle 30 Sekunden prüft der Server: chrony-Dienst, NTP-Synchronisation, Erreichbarkeit der Zeitquellen und Zertifikat-Laufzeit. Ein Problem wird erst nach der Karenzzeit gemeldet (Zustand 'wird beobachtet')." />
        </h2>
        <button @click="loadStatus" class="text-xs text-slate-400 hover:text-slate-600 transition-colors">↻ Aktualisieren</button>
      </div>
      <p v-if="status.length === 0" class="text-xs text-slate-400 italic">Noch keine Prüfung gelaufen (die erste folgt kurz nach dem Start).</p>
      <ul v-else class="divide-y divide-slate-100 dark:divide-slate-700">
        <li v-for="s in status" :key="s.key" class="py-2 flex items-start gap-3">
          <span class="mt-0.5 text-[11px] font-bold px-2 py-0.5 rounded-full whitespace-nowrap" :class="stateClass(s.state, s.severity)">{{ stateLabel(s.state) }}</span>
          <div class="min-w-0">
            <div class="text-sm text-slate-700 dark:text-slate-200">{{ s.state === 'ok' ? okLabel(s.key) : s.title }}</div>
            <div v-if="s.state !== 'ok' && s.detail" class="text-xs text-slate-400 break-words">{{ s.detail }}</div>
            <div v-if="s.since" class="text-[11px] text-slate-400">seit {{ fmt(s.since) }}</div>
          </div>
        </li>
      </ul>
    </div>

    <fieldset :disabled="!admin" class="space-y-4 disabled:opacity-90">

      <!-- Mail -->
      <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-5 shadow-sm space-y-3">
        <div class="flex items-center justify-between">
          <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">
            E-Mail
            <HelpHint text="Meldungen per SMTP über ein Mail-Gateway. Intern reicht meist Server und Port 25 ohne Anmeldung und ohne TLS." />
          </h2>
          <label class="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
            <input v-model="cfg.mail_enabled" type="checkbox" class="rounded border-slate-300 text-ks-600 focus:ring-ks-500" /> aktiviert
          </label>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div class="sm:col-span-2">
            <label :class="lbl">Mail-Server</label>
            <input v-model="cfg.mail_host" type="text" placeholder="mail.example.com" :class="inp + ' font-mono'" />
          </div>
          <div>
            <label :class="lbl">Port</label>
            <input v-model.number="cfg.mail_port" type="number" min="1" max="65535" :class="inp + ' font-mono'" />
          </div>
          <div class="sm:col-span-3">
            <label :class="lbl">Absender
              <HelpHint text="Adresse, die als Absender erscheint. Das Mail-Gateway muss sie annehmen." />
            </label>
            <input v-model="cfg.mail_from" type="text" placeholder="chrony-webui@example.com" :class="inp + ' font-mono'" />
          </div>
          <div class="sm:col-span-3">
            <label :class="lbl">Empfänger (durch Komma getrennt, max. 10)</label>
            <input v-model="mailTo" type="text" placeholder="admin@example.com, ops@example.com" :class="inp + ' font-mono'" />
          </div>
        </div>
        <label class="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
          <input v-model="cfg.mail_starttls" type="checkbox" class="rounded border-slate-300 text-ks-600 focus:ring-ks-500" />
          STARTTLS verwenden <HelpHint text="Nur ankreuzen, wenn der Mail-Server es anbietet. Das interne Gateway tut das nicht." />
        </label>
        <div class="flex items-center gap-3">
          <button @click="test('mail')" :disabled="testing" type="button"
            class="bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 disabled:opacity-50 text-slate-700 dark:text-slate-200 text-sm font-medium px-4 py-1.5 rounded-lg transition-colors">
            Test-Mail senden
          </button>
          <span v-if="testRes.mail" class="text-xs" :class="testRes.mail.ok ? 'text-green-600' : 'text-red-500'">{{ testRes.mail.ok ? '✓' : '✗' }} {{ testRes.mail.detail }}</span>
        </div>
        <p class="text-[11px] text-slate-400">Der Test nutzt die <strong>gespeicherten</strong> Einstellungen – erst speichern, dann testen.</p>
      </div>

      <!-- Syslog -->
      <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-5 shadow-sm space-y-3">
        <div class="flex items-center justify-between">
          <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">
            Syslog
            <HelpHint text="Leitet jedes Ereignis als Syslog-Nachricht (RFC 5424) an einen zentralen Server weiter, z. B. den rsyslog-Server. Auch Ereignisse, die keine Mail auslösen (z. B. Anmeldungen), gehen hierüber." />
          </h2>
          <label class="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
            <input v-model="cfg.syslog_enabled" type="checkbox" class="rounded border-slate-300 text-ks-600 focus:ring-ks-500" /> aktiviert
          </label>
        </div>
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div class="col-span-2">
            <label :class="lbl">Syslog-Server</label>
            <input v-model="cfg.syslog_host" type="text" placeholder="syslog.example.com" :class="inp + ' font-mono'" />
          </div>
          <div>
            <label :class="lbl">Port</label>
            <input v-model.number="cfg.syslog_port" type="number" min="1" max="65535" :class="inp + ' font-mono'" />
          </div>
          <div>
            <label :class="lbl">Protokoll
              <HelpHint text="UDP ist üblich und schnell, meldet aber keinen Fehler, wenn nichts ankommt. TCP merkt, wenn der Server nicht erreichbar ist." />
            </label>
            <select v-model="cfg.syslog_proto" :class="inp"><option value="udp">UDP</option><option value="tcp">TCP</option></select>
          </div>
          <div class="col-span-2">
            <label :class="lbl">Facility
              <HelpHint text="Kennzeichnet die Herkunft der Meldung, damit der Syslog-Server sie in eine eigene Datei sortieren kann. Üblich sind local0 bis local7." />
            </label>
            <select v-model="cfg.syslog_facility" :class="inp"><option v-for="f in facilities" :key="f" :value="f">{{ f }}</option></select>
          </div>
          <div class="col-span-2">
            <label :class="lbl">Tag (Programmname)</label>
            <input v-model="cfg.syslog_tag" type="text" :class="inp + ' font-mono'" />
          </div>
        </div>
        <div class="flex items-center gap-3">
          <button @click="test('syslog')" :disabled="testing" type="button"
            class="bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 disabled:opacity-50 text-slate-700 dark:text-slate-200 text-sm font-medium px-4 py-1.5 rounded-lg transition-colors">
            Test-Nachricht senden
          </button>
          <span v-if="testRes.syslog" class="text-xs" :class="testRes.syslog.ok ? 'text-green-600' : 'text-red-500'">{{ testRes.syslog.ok ? '✓' : '✗' }} {{ testRes.syslog.detail }}</span>
        </div>
      </div>

      <!-- Ereignisse + Schwellen -->
      <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-5 shadow-sm space-y-4">
        <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">
          Wann melden?
          <HelpHint text="Gruppen lassen sich einzeln abschalten. Abgeschaltete Gruppen erscheinen weiter in der Ereignisliste, werden aber nicht per Mail oder Syslog versendet." />
        </h2>
        <div class="space-y-2">
          <label v-for="g in groups" :key="g.key" class="flex items-start gap-2.5 text-sm text-slate-600 dark:text-slate-300 cursor-pointer">
            <input v-model="cfg[g.key]" type="checkbox" class="mt-0.5 rounded border-slate-300 text-ks-600 focus:ring-ks-500" />
            <span><span class="font-medium text-slate-700 dark:text-slate-200">{{ g.label }}</span>
              <span class="block text-xs text-slate-400">{{ g.desc }}</span></span>
          </label>
        </div>

        <hr class="border-slate-100 dark:border-slate-700" />

        <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div>
            <label :class="lbl">Karenzzeit (min)
              <HelpHint text="Ein Problem muss so lange bestehen, bevor gemeldet wird. Verhindert Alarme bei kurzem Flackern, z. B. direkt nach einem Neustart. 0 = sofort." />
            </label>
            <input v-model.number="cfg.grace_minutes" type="number" min="0" max="1440" :class="inp + ' font-mono'" />
          </div>
          <div>
            <label :class="lbl">Erinnerung (Std.)
              <HelpHint text="Wiederholt die Meldung, solange das Problem besteht. 0 = nur einmal melden." />
            </label>
            <input v-model.number="cfg.repeat_hours" type="number" min="0" max="720" :class="inp + ' font-mono'" />
          </div>
          <div>
            <label :class="lbl">Zertifikat Warnung (Tage)
              <HelpHint text="Meldet als WARNUNG, wenn das Zertifikat weniger als diese Tage gültig ist." />
            </label>
            <input v-model.number="cfg.cert_warn_days" type="number" min="1" max="365" :class="inp + ' font-mono'" />
          </div>
          <div>
            <label :class="lbl">Zertifikat kritisch (Tage)
              <HelpHint text="Ab dieser Restlaufzeit gilt die Meldung als KRITISCH. Muss kleiner oder gleich der Warnschwelle sein." />
            </label>
            <input v-model.number="cfg.cert_crit_days" type="number" min="1" max="365" :class="inp + ' font-mono'" />
          </div>
        </div>
        <label class="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
          <input v-model="cfg.recovery" type="checkbox" class="rounded border-slate-300 text-ks-600 focus:ring-ks-500" />
          Auch melden, wenn ein Problem behoben ist ("Wieder in Ordnung")
        </label>
      </div>
    </fieldset>

    <div class="flex items-center gap-3">
      <button v-if="admin" @click="save" :disabled="saving"
        class="bg-ks-600 hover:bg-ks-700 disabled:opacity-50 text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors shadow-sm">
        {{ saving ? 'Speichern…' : 'Speichern' }}
      </button>
      <button v-if="admin" @click="load" class="text-sm text-slate-400 hover:text-slate-600 transition-colors">Zurücksetzen</button>
      <span v-if="saved" class="text-sm text-green-500 font-medium">✓ Gespeichert</span>
      <span v-if="error" class="text-sm text-red-500">{{ error }}</span>
      <span v-if="!admin" class="text-xs text-slate-400">Nur Administratoren können die Einstellungen ändern.</span>
    </div>

    <!-- Ereignisliste -->
    <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl overflow-hidden shadow-sm">
      <div class="px-4 py-3 border-b border-slate-100 dark:border-slate-700 flex items-center justify-between">
        <div>
          <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">
            Letzte Ereignisse
            <HelpHint text="Die letzten 200 Ereignisse seit dem Start der WebUI (geht bei einem Neustart verloren). Die Spalten Mail und Syslog zeigen, ob die Meldung versendet wurde." />
          </h2>
        </div>
        <button @click="loadEvents" class="text-xs text-slate-400 hover:text-slate-600 transition-colors">↻ Aktualisieren</button>
      </div>
      <div v-if="events.length === 0" class="px-4 py-6 text-slate-400 text-sm text-center">Noch keine Ereignisse</div>
      <div v-else class="max-h-96 overflow-y-auto">
        <table class="w-full text-sm">
          <thead class="text-xs text-slate-500 dark:text-slate-400 uppercase bg-slate-50 dark:bg-slate-700/40 sticky top-0">
            <tr>
              <th class="px-4 py-2 text-left">Zeit</th>
              <th class="px-4 py-2 text-left">Stufe</th>
              <th class="px-4 py-2 text-left">Ereignis</th>
              <th class="px-4 py-2 text-left">Mail</th>
              <th class="px-4 py-2 text-left">Syslog</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-700">
            <tr v-for="(e, i) in events" :key="i">
              <td class="px-4 py-2 font-mono text-xs text-slate-400 whitespace-nowrap">{{ fmt(e.ts) }}</td>
              <td class="px-4 py-2"><span class="text-[11px] font-bold px-2 py-0.5 rounded-full" :class="sevClass(e)">{{ e.state === 'recovery' ? 'OK' : sevLabel(e.severity) }}</span></td>
              <td class="px-4 py-2 text-slate-700 dark:text-slate-200">
                {{ e.title }}<span v-if="e.actor" class="text-xs text-slate-400"> · {{ e.actor }}</span>
                <div v-if="e.detail" class="text-xs text-slate-400 break-words">{{ e.detail }}</div>
              </td>
              <td class="px-4 py-2 text-xs" :class="sentClass(e.sent?.mail)">{{ e.sent?.mail || '…' }}</td>
              <td class="px-4 py-2 text-xs" :class="sentClass(e.sent?.syslog)">{{ e.sent?.syslog || '…' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { api, isAdmin } from '../api.js'
import HelpHint from './HelpHint.vue'

const admin = isAdmin()
const lbl = 'block text-xs font-medium text-slate-400 uppercase tracking-wide mb-1'
const inp = 'w-full bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-2 text-sm text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors disabled:opacity-70'

const groups = [
  { key: 'ev_sync',     label: 'NTP nicht synchron / Zeitquelle nicht erreichbar', desc: 'Stratum 0 oder 16, keine nutzbare Quelle oder eine konfigurierte Quelle antwortet nicht (reach 0).' },
  { key: 'ev_service',  label: 'chrony-Dienst gestoppt',                           desc: 'Der Dienst läuft nicht – der Server liefert dann keine Zeit mehr an die Clients.' },
  { key: 'ev_cert',     label: 'Zertifikat läuft ab',                              desc: 'Restlaufzeit unter der Warn-/kritischen Schwelle oder Erneuerung fehlgeschlagen.' },
  { key: 'ev_security', label: 'Sicherheit und Änderungen',                        desc: 'Fehlgeschlagene Anmeldungen (Mail ab 5 Versuchen von einer IP in 10 Minuten), Änderungen an Konfiguration, Benutzern, AD und Zertifikat, Neustarts.' },
]

const cfg = reactive({
  mail_enabled: false, mail_host: '', mail_port: 25, mail_from: '', mail_to: [], mail_starttls: false,
  syslog_enabled: false, syslog_host: '', syslog_port: 514, syslog_proto: 'udp', syslog_facility: 'local0', syslog_tag: 'chrony-webui',
  ev_sync: true, ev_service: true, ev_cert: true, ev_security: true,
  cert_warn_days: 30, cert_crit_days: 7, grace_minutes: 3, repeat_hours: 24, recovery: true,
})
const mailTo     = ref('')
const facilities = ref(['local0'])
const status     = ref([])
const events     = ref([])
const saving     = ref(false)
const saved      = ref(false)
const error      = ref('')
const testing    = ref(false)
const testRes    = reactive({})

async function load() {
  error.value = ''
  try {
    const r = await api.notifySettings()
    facilities.value = r.facilities || facilities.value
    Object.assign(cfg, r)
    delete cfg.facilities
    mailTo.value = (r.mail_to || []).join(', ')
  } catch { error.value = 'Laden fehlgeschlagen' }
}
async function loadStatus() { try { status.value = await api.notifyStatus() } catch { status.value = [] } }
async function loadEvents() { try { events.value = await api.notifyEvents() } catch { events.value = [] } }

async function save() {
  error.value = ''; saved.value = false; saving.value = true
  try {
    const r = await api.putNotifySettings({ ...cfg, mail_to: mailTo.value })
    Object.assign(cfg, r); mailTo.value = (r.mail_to || []).join(', ')
    saved.value = true
    setTimeout(() => saved.value = false, 3000)
    loadEvents()
  } catch (e) {
    error.value = e.response?.data?.detail || 'Fehler beim Speichern'
  } finally { saving.value = false }
}

async function test(channel) {
  testing.value = true; delete testRes[channel]
  try {
    const r = await api.notifyTest(channel)
    Object.assign(testRes, r)
  } catch (e) {
    testRes[channel] = { ok: false, detail: e.response?.data?.detail || 'Fehler' }
  } finally { testing.value = false; loadEvents() }
}

const okLabels = { service: 'chrony-Dienst läuft', sync: 'NTP synchron', sources: 'Alle Zeitquellen erreichbar', cert: 'Zertifikat-Laufzeit ausreichend' }
const okLabel = k => okLabels[k] || k
const stateLabel = s => ({ ok: 'OK', pending: 'wird beobachtet', problem: 'PROBLEM' }[s] || s)
function stateClass(state, sev) {
  if (state === 'ok')      return 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400'
  if (state === 'pending') return 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400'
  return sev === 'warning' ? 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400'
                           : 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'
}
const sevLabel = s => ({ critical: 'KRITISCH', warning: 'WARNUNG', info: 'INFO' }[s] || s)
function sevClass(e) {
  if (e.state === 'recovery' || e.severity === 'info')
    return e.state === 'recovery' ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400'
                                  : 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300'
  return e.severity === 'warning' ? 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400'
                                  : 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'
}
function sentClass(v) {
  if (!v) return 'text-slate-300'
  if (v === 'ok') return 'text-green-600 dark:text-green-400'
  if (v.startsWith('Fehler')) return 'text-red-500'
  return 'text-slate-400'
}
const fmt = ts => new Date(ts * 1000).toLocaleString('de-DE')

let timer
onMounted(() => {
  load(); loadStatus(); loadEvents()
  timer = setInterval(() => { loadStatus(); loadEvents() }, 30000)
})
onUnmounted(() => clearInterval(timer))
</script>
