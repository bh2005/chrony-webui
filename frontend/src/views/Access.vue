<template>
  <div class="space-y-5 max-w-6xl">
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <div>
        <h1 class="text-xl font-bold text-slate-800 dark:text-slate-100">Zugriffe</h1>
        <p class="text-xs text-slate-400 dark:text-slate-500 mt-0.5">
          Welche Clients diesen NTP-Server abfragen und wer auf die WebUI zugreift
        </p>
      </div>
      <label class="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400 cursor-pointer select-none">
        <input v-model="autoRefresh" type="checkbox" class="rounded border-slate-300 text-ks-600 focus:ring-ks-500" />
        Automatisch aktualisieren (30 s)
        <span v-if="lastUpdate" class="text-slate-400 font-mono">· {{ lastUpdate }}</span>
      </label>
    </div>

    <!-- Kennzahlen -->
    <div class="grid grid-cols-2 md:grid-cols-4 gap-3">
      <div v-for="s in stats" :key="s.label"
        class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-3 shadow-sm">
        <div class="text-xs text-slate-400 dark:text-slate-500 uppercase tracking-wide">{{ s.label }}
          <HelpHint v-if="s.help" :text="s.help" /></div>
        <div class="text-2xl font-semibold font-mono mt-1" :class="s.cls || 'text-slate-800 dark:text-slate-100'">{{ s.value }}</div>
        <div v-if="s.hint" class="text-[11px] text-slate-400 mt-0.5">{{ s.hint }}</div>
      </div>
    </div>

    <!-- NTP-Clients -->
    <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl overflow-hidden shadow-sm">
      <div class="px-4 py-3 border-b border-slate-100 dark:border-slate-700 flex items-center justify-between gap-3 flex-wrap">
        <div>
          <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">NTP-Clients <HelpHint text="Hosts, die diesen Server als Zeitquelle abfragen. Die Liste stammt aus chrony (chronyc clients) und wird beim Neustart von chrony zurückgesetzt." /></h2>
          <p class="text-xs text-slate-400 dark:text-slate-500 mt-0.5">
            Hosts, die diesen Server per NTP abgefragt haben (<code class="font-mono">chronyc clients</code>)
          </p>
        </div>
        <div class="flex items-center gap-3">
          <button @click="exportClientsCsv" :disabled="sortedClients.length === 0"
            class="text-xs text-ks-600 dark:text-ks-400 hover:text-ks-800 disabled:opacity-40 disabled:cursor-not-allowed font-medium flex items-center gap-1 transition-colors">
            <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5 5-5M12 15V3"/>
            </svg>CSV exportieren
          </button>
          <button @click="loadAll" class="text-xs text-slate-400 hover:text-slate-600 transition-colors">↻ Aktualisieren</button>
        </div>
      </div>

      <div v-if="clients.length" class="px-4 pt-3 flex items-center gap-3 flex-wrap">
        <input v-model="clientFilter" type="text" placeholder="Filtern nach IP oder Hostname…"
          class="flex-1 min-w-[12rem] bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-1.5 text-sm font-mono text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors" />
        <label class="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400 cursor-pointer select-none">
          <input v-model="onlyActive" type="checkbox" class="rounded border-slate-300 text-ks-600 focus:ring-ks-500" />
          nur aktiv (letzte 15 min) <HelpHint text="Blendet Clients aus, die in den letzten 15 Minuten nichts abgefragt haben." />
        </label>
      </div>

      <div v-if="loadError" class="px-4 py-6 text-red-500 text-sm text-center">{{ loadError }}</div>
      <div v-else-if="clients.length === 0" class="px-4 py-6 text-slate-400 dark:text-slate-500 text-sm text-center">
        Keine NTP-Anfragen bisher
      </div>
      <div v-else-if="sortedClients.length === 0" class="px-4 py-6 text-slate-400 dark:text-slate-500 text-sm text-center">
        Kein Client passt zum Filter
      </div>
      <div v-else class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead class="text-xs text-slate-500 dark:text-slate-400 uppercase bg-slate-50 dark:bg-slate-700/40">
            <tr>
              <th v-for="col in columns" :key="col.key" @click="sortBy(col.key)"
                class="px-4 py-2 cursor-pointer select-none hover:text-slate-700 dark:hover:text-slate-200"
                :class="col.align === 'right' ? 'text-right' : 'text-left'">
                {{ col.label }}<span v-if="sortKey === col.key" class="ml-1">{{ sortDir === 1 ? '▲' : '▼' }}</span>
                <HelpHint v-if="col.help" placement="bottom" :text="col.help" @click.stop />
              </th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-700">
            <tr v-for="c in sortedClients" :key="c.address">
              <td class="px-4 py-2.5 font-mono text-xs text-slate-700 dark:text-slate-200">{{ c.address }}</td>
              <td class="px-4 py-2.5 text-xs text-slate-500 dark:text-slate-300 break-all">
                {{ c.hostname || '—' }}
              </td>
              <td class="px-4 py-2.5 text-right font-mono text-slate-600 dark:text-slate-300">{{ c.ntp_hits }}</td>
              <td class="px-4 py-2.5 text-right font-mono" :class="c.ntp_drops > 0 ? 'text-amber-500' : 'text-slate-400'">{{ c.ntp_drops }}</td>
              <td class="px-4 py-2.5 text-right font-mono text-xs" :class="isActive(c) ? 'text-green-600 dark:text-green-400' : 'text-slate-400'">
                {{ formatAgo(c.ntp_last_seconds) }}
              </td>
              <td class="px-4 py-2.5 text-right font-mono text-xs text-slate-400">{{ c.cmd_hits }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="clients.length" class="px-4 py-2 border-t border-slate-100 dark:border-slate-700 text-xs text-slate-400">
        {{ sortedClients.length }} von {{ clients.length }} Clients
        <span class="ml-2">· Hostnamen werden im Hintergrund per Reverse-DNS aufgelöst und beim nächsten Aktualisieren angezeigt</span>
      </div>
    </div>

    <!-- Web/API-Zugriffs-Log -->
    <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl overflow-hidden shadow-sm">
      <div class="px-4 py-3 border-b border-slate-100 dark:border-slate-700 flex items-center justify-between gap-3 flex-wrap">
        <div>
          <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">Web/API-Zugriffs-Log <HelpHint text="Zugriffe auf die WebUI und ihre API, nicht auf NTP. Login-Versuche (/auth/login) sind hervorgehoben. Die IP stammt aus den Headern von Nginx." /></h2>
          <p class="text-xs text-slate-400 dark:text-slate-500 mt-0.5">
            Letzte {{ accessLog.length }} Requests dieser WebUI (rollierend, geht bei Backend-Neustart verloren)
          </p>
        </div>
        <button @click="exportAccessLogCsv" :disabled="filteredAccessLog.length === 0"
          class="text-xs text-ks-600 dark:text-ks-400 hover:text-ks-800 disabled:opacity-40 disabled:cursor-not-allowed font-medium flex items-center gap-1 transition-colors">
          <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5 5-5M12 15V3"/>
          </svg>CSV exportieren
        </button>
      </div>
      <div v-if="accessLog.length" class="px-4 pt-3">
        <input v-model="logFilter" type="text" placeholder="Filtern nach IP, Methode, Pfad oder Status…"
          class="w-full bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-1.5 text-sm font-mono text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors" />
      </div>
      <div v-if="accessLog.length === 0" class="px-4 py-6 text-slate-400 dark:text-slate-500 text-sm text-center">
        Noch keine Zugriffe protokolliert
      </div>
      <div v-else-if="filteredAccessLog.length === 0" class="px-4 py-6 text-slate-400 dark:text-slate-500 text-sm text-center">
        Kein Eintrag passt zum Filter
      </div>
      <div v-else class="max-h-96 overflow-y-auto">
        <table class="w-full text-sm">
          <thead class="text-xs text-slate-500 dark:text-slate-400 uppercase bg-slate-50 dark:bg-slate-700/40 sticky top-0">
            <tr>
              <th class="px-4 py-2 text-left">Zeit</th>
              <th class="px-4 py-2 text-left">IP</th>
              <th class="px-4 py-2 text-left">Methode</th>
              <th class="px-4 py-2 text-left">Pfad</th>
              <th class="px-4 py-2 text-right">Status</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-700">
            <tr v-for="(l, i) in filteredAccessLog" :key="i" :class="l.path === '/auth/login' ? 'bg-ks-50 dark:bg-ks-900/10' : ''">
              <td class="px-4 py-2 font-mono text-xs text-slate-400">{{ formatTime(l.ts) }}</td>
              <td class="px-4 py-2 font-mono text-xs text-slate-700 dark:text-slate-200">{{ l.ip }}</td>
              <td class="px-4 py-2 font-mono text-xs text-slate-500">{{ l.method }}</td>
              <td class="px-4 py-2 font-mono text-xs text-slate-600 dark:text-slate-300">{{ l.path }}</td>
              <td class="px-4 py-2 text-right font-mono text-xs" :class="l.status >= 400 ? 'text-red-500' : 'text-green-600 dark:text-green-400'">{{ l.status }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { api } from '../api.js'
import HelpHint from '../components/HelpHint.vue'

const ACTIVE_SECONDS = 15 * 60

const clients      = ref([])
const accessLog    = ref([])
const clientFilter = ref('')
const logFilter    = ref('')
const onlyActive   = ref(false)
const autoRefresh  = ref(true)
const lastUpdate   = ref('')
const loadError    = ref('')

const columns = [
  { key: 'address',          label: 'IP',            align: 'left',  help: 'Absender-Adresse der Anfrage. Hinter einem NAT oder Proxy ist das die Adresse dieses Geräts, nicht die des eigentlichen Clients.' },
  { key: 'hostname',         label: 'Hostname',      align: 'left',  help: 'Per Reverse-DNS ermittelt. Bleibt leer, wenn es keinen PTR-Eintrag gibt oder die Auflösung noch läuft.' },
  { key: 'ntp_hits',         label: 'NTP-Anfragen',  align: 'right', help: 'Anzahl der NTP-Zeitabfragen dieses Clients, die chrony gezählt hat.' },
  { key: 'ntp_drops',        label: 'Verworfen',     align: 'right', help: 'Davon wegen Rate-Limiting nicht beantwortete Anfragen.' },
  { key: 'ntp_last_seconds', label: 'Letzte Anfrage', align: 'right', help: 'Zeit seit der letzten NTP-Anfrage dieses Clients. Grün = innerhalb der letzten 15 Minuten.' },
  { key: 'cmd_hits',         label: 'Cmd-Anfragen',  align: 'right', help: 'chronyc-Kommandos dieses Hosts (z. B. Monitoring oder chronyc von dort), keine Zeitabfragen.' },
]
const sortKey = ref('ntp_last_seconds')
const sortDir = ref(1)                       // 1 = aufsteigend

function sortBy(key) {
  if (sortKey.value === key) sortDir.value = -sortDir.value
  else { sortKey.value = key; sortDir.value = key === 'address' || key === 'hostname' ? 1 : -1 }
}

function ipToNum(ip) {
  const p = ip.split('.').map(Number)
  return p.length === 4 && p.every(n => n >= 0 && n <= 255) ? ((p[0] * 256 + p[1]) * 256 + p[2]) * 256 + p[3] : null
}

function isActive(c) { return c.ntp_last_seconds !== null && c.ntp_last_seconds <= ACTIVE_SECONDS }

const sortedClients = computed(() => {
  const q = clientFilter.value.trim().toLowerCase()
  let rows = clients.value.filter(c =>
    (!q || c.address.toLowerCase().includes(q) || (c.hostname || '').toLowerCase().includes(q)) &&
    (!onlyActive.value || isActive(c))
  )
  const key = sortKey.value, dir = sortDir.value
  const val = c => {
    if (key === 'address') { const n = ipToNum(c.address); return n === null ? c.address : n }
    if (key === 'hostname') return (c.hostname || '').toLowerCase()
    const v = c[key]
    return v === null || v === undefined ? Infinity : v      // "nie" ans Ende der Zeitsortierung
  }
  return [...rows].sort((a, b) => {
    const x = val(a), y = val(b)
    return (x < y ? -1 : x > y ? 1 : 0) * dir
  })
})

const stats = computed(() => {
  const total  = clients.value.length
  const active = clients.value.filter(isActive).length
  const hits   = clients.value.reduce((n, c) => n + c.ntp_hits, 0)
  const drops  = clients.value.reduce((n, c) => n + c.ntp_drops, 0)
  return [
    { label: 'Clients gesamt',  value: total,
      help: 'Anzahl verschiedener Hosts, die diesen NTP-Server abgefragt haben. chrony merkt sich nur eine begrenzte Zahl (clientloglimit) und vergisst ältere Clients.' },
    { label: 'Aktiv (15 min)',  value: active, cls: active ? 'text-green-600 dark:text-green-400' : undefined,
      help: 'Clients mit mindestens einer NTP-Anfrage in den letzten 15 Minuten. Clients, die seltener abfragen, zählen hier nicht mit.' },
    { label: 'NTP-Anfragen',    value: hits.toLocaleString('de-DE'),
      help: 'Summe der NTP-Anfragen aller Clients, die chrony noch gespeichert hat. Kein Gesamtzähler seit dem Start.' },
    { label: 'Verworfen',       value: drops.toLocaleString('de-DE'), cls: drops ? 'text-amber-500' : undefined,
      help: 'Anfragen, die chrony wegen Rate-Limiting nicht beantwortet hat. Einzelne sind normal; viele deuten auf Clients hin, die zu oft abfragen, oder auf Überlast.',
      hint: drops ? 'Rate-Limit/Überlast prüfen' : undefined },
  ]
})

const filteredAccessLog = computed(() => {
  const q = logFilter.value.trim().toLowerCase()
  if (!q) return accessLog.value
  return accessLog.value.filter(l =>
    l.ip.toLowerCase().includes(q) ||
    l.method.toLowerCase().includes(q) ||
    l.path.toLowerCase().includes(q) ||
    String(l.status).includes(q)
  )
})

function formatAgo(s) {
  if (s === null || s === undefined) return '—'
  if (s < 90)        return s + ' s'
  if (s < 5400)      return Math.round(s / 60) + ' min'
  if (s < 129600)    return Math.round(s / 3600) + ' h'
  return Math.round(s / 86400) + ' d'
}
function formatTime(ts) { return new Date(ts * 1000).toLocaleString('de-DE') }

async function loadAll() {
  loadError.value = ''
  try {
    const [c, l] = await Promise.all([api.clients(), api.accessLog()])
    clients.value = c
    accessLog.value = l
    lastUpdate.value = new Date().toLocaleTimeString('de-DE')
  } catch (e) {
    loadError.value = e.response?.data?.detail || 'Laden fehlgeschlagen'
  }
}

function csvCell(v) {
  if (v === null || v === undefined) return ''
  const s = String(v)
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
}
function downloadCsv(filename, rows) {
  const csv = rows.map(row => row.map(csvCell).join(',')).join('\r\n')
  const blob = new Blob(['﻿' + csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = filename
  document.body.appendChild(a); a.click(); a.remove()
  URL.revokeObjectURL(url)
}
function stamp() { return new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-') }

function exportClientsCsv() {
  const header = ['IP', 'Hostname', 'NTP-Anfragen', 'NTP-Verworfen', 'Letzte-Anfrage-s', 'Cmd-Anfragen', 'Cmd-Verworfen', 'Letzte-Cmd-Anfrage-s']
  const rows = sortedClients.value.map(c => [
    c.address, c.hostname, c.ntp_hits, c.ntp_drops, c.ntp_last_seconds, c.cmd_hits, c.cmd_drops, c.cmd_last_seconds,
  ])
  downloadCsv(`chrony-ntp-clients_${stamp()}.csv`, [header, ...rows])
}
function exportAccessLogCsv() {
  const header = ['Zeit', 'IP', 'Methode', 'Pfad', 'Status']
  const rows = filteredAccessLog.value.map(l => [formatTime(l.ts), l.ip, l.method, l.path, l.status])
  downloadCsv(`chrony-access-log_${stamp()}.csv`, [header, ...rows])
}

let timer = null
function startTimer() { stopTimer(); timer = setInterval(loadAll, 30000) }
function stopTimer()  { if (timer) { clearInterval(timer); timer = null } }
watch(autoRefresh, on => on ? startTimer() : stopTimer())

onMounted(async () => {
  await loadAll()
  setTimeout(loadAll, 3000)          // Hostnamen kommen aus dem Hintergrund-Lookup -> kurz danach erneut holen
  if (autoRefresh.value) startTimer()
})
onUnmounted(stopTimer)
</script>
