<template>
  <div class="space-y-5 max-w-5xl">
    <h1 class="text-xl font-bold text-slate-800 dark:text-slate-100">Benutzerverwaltung</h1>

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

    <p v-if="msg" class="text-sm rounded-lg px-3 py-2"
       :class="msgErr ? 'bg-red-50 dark:bg-red-900/30 text-red-600 dark:text-red-300' : 'bg-green-50 dark:bg-green-900/30 text-green-700 dark:text-green-300'">{{ msg }}</p>

    <!-- Tab: Benutzer -->
    <div v-if="activeTab === 'users'" class="space-y-5">
      <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl shadow-sm overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="text-left text-xs uppercase tracking-wide text-slate-400 border-b border-slate-200 dark:border-slate-700">
              <th class="px-4 py-3">Benutzer</th>
              <th class="px-4 py-3">Quelle <HelpHint placement="bottom" text="AD = Anmeldung über das Active Directory, das Konto entsteht beim ersten Login. lokal = in der WebUI angelegt, Passwort wird hier gespeichert." /></th>
              <th class="px-4 py-3">Rolle <HelpHint placement="bottom" text="admin darf Konfiguration, Dienst, Zertifikate und Benutzer ändern. viewer darf alles ansehen, aber nichts ändern." /></th>
              <th class="px-4 py-3">Aktiv <HelpHint placement="bottom" text="Deaktivierte Benutzer können sich nicht anmelden. Das Konto bleibt erhalten." /></th>
              <th class="px-4 py-3">Letzter Login <HelpHint placement="bottom" text="Zeitpunkt der letzten erfolgreichen Anmeldung an der WebUI." /></th>
              <th class="px-4 py-3 text-right">Aktionen</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="u in users" :key="u.id" class="border-b border-slate-100 dark:border-slate-700/60 last:border-0">
              <td class="px-4 py-2.5">
                <div class="font-medium text-slate-800 dark:text-slate-100">{{ u.username }}</div>
                <div class="text-xs text-slate-400">{{ u.full_name }}<span v-if="u.email"> · {{ u.email }}</span></div>
              </td>
              <td class="px-4 py-2.5">
                <span class="text-xs px-2 py-0.5 rounded-full"
                  :class="u.source === 'ldap' ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300' : 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300'">
                  {{ u.source === 'ldap' ? 'AD' : 'lokal' }}
                </span>
              </td>
              <td class="px-4 py-2.5">
                <select :value="u.role" @change="setRole(u, $event.target.value)"
                  class="bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-2 py-1 text-sm text-slate-800 dark:text-slate-100">
                  <option value="admin">admin</option>
                  <option value="viewer">viewer</option>
                </select>
              </td>
              <td class="px-4 py-2.5">
                <input type="checkbox" :checked="u.active" @change="setActive(u, $event.target.checked)" />
              </td>
              <td class="px-4 py-2.5 text-xs text-slate-500 dark:text-slate-400">{{ fmt(u.last_login) }}</td>
              <td class="px-4 py-2.5 text-right whitespace-nowrap space-x-3">
                <button v-if="u.source === 'local'" @click="resetPw(u)" title="Vergibt ein neues Passwort für dieses lokale Konto und beendet dessen Sitzungen" class="text-xs text-ks-600 dark:text-ks-400 hover:underline">Passwort setzen</button>
                <button @click="revoke(u)" title="Meldet den Benutzer überall ab; er muss sich neu anmelden" class="text-xs text-ks-600 dark:text-ks-400 hover:underline">Sitzungen beenden</button>
                <button @click="remove(u)" title="Löscht das Konto endgültig. AD-Benutzer können sich beim nächsten Login neu anlegen." class="text-xs text-red-500 hover:underline">Löschen</button>
              </td>
            </tr>
            <tr v-if="!users.length"><td colspan="6" class="px-4 py-6 text-center text-slate-400">Keine Benutzer</td></tr>
          </tbody>
        </table>
      </div>

      <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-6 shadow-sm space-y-4 max-w-xl">
        <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">Lokalen Benutzer anlegen <HelpHint text="Für Konten ohne Active Directory. Die Rolle viewer ist nur lesend, admin darf alles ändern. Das Passwort muss mindestens 8 Zeichen haben." /></h2>
        <div class="grid grid-cols-2 gap-3">
          <input v-model="nu.username" placeholder="Benutzername" autocomplete="off" :class="inp" />
          <select v-model="nu.role" :class="inp"><option value="viewer">viewer</option><option value="admin">admin</option></select>
          <input v-model="nu.full_name" placeholder="Anzeigename (optional)" :class="inp" />
          <input v-model="nu.email" placeholder="E-Mail (optional)" :class="inp" />
          <input v-model="nu.password" type="password" placeholder="Passwort (min. 8 Zeichen)" autocomplete="new-password" :class="inp + ' col-span-2'" />
        </div>
        <button @click="create" :disabled="!nu.username || !nu.password"
          class="bg-ks-600 hover:bg-ks-700 disabled:opacity-50 text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors shadow-sm">Anlegen</button>
        <p class="text-xs text-slate-400">AD-Benutzer müssen nicht angelegt werden: sie entstehen beim ersten Login (Rolle viewer, per Admin-Gruppe admin).</p>
      </div>
    </div>

    <!-- Tab: AD / LDAP -->
    <div v-if="activeTab === 'ldap'" class="space-y-5">
      <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-6 shadow-sm space-y-4 max-w-2xl">
        <div class="flex items-center justify-between">
          <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">Active Directory / LDAP <HelpHint text="Ermöglicht die Anmeldung mit AD-Konten. Erst speichern, dann mit Verbindung testen prüfen und danach aktivieren. Die lokalen Konten bleiben als Rückfall erhalten." /></h2>
          <label class="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
            <input type="checkbox" v-model="ldap.enabled" /> aktiviert
          </label>
        </div>
        <p v-if="ldapInstalled === false" class="text-sm text-red-500">Das Python-Paket ldap3 ist auf dem Server nicht installiert.</p>

        <div v-for="f in fields" :key="f.key">
          <label class="block text-xs font-medium text-slate-400 uppercase tracking-wide mb-1">{{ f.label }}</label>
          <input v-if="f.type !== 'bool'" v-model="ldap[f.key]" :placeholder="f.ph || ''" :class="inp + ' font-mono'" />
          <label v-else class="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
            <input type="checkbox" v-model="ldap[f.key]" /> {{ f.hint }}
          </label>
          <p v-if="f.hint && f.type !== 'bool'" class="text-xs text-slate-400 mt-1">{{ f.hint }}</p>
        </div>

        <div class="flex items-center gap-3">
          <button @click="saveLdap" class="bg-ks-600 hover:bg-ks-700 text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors shadow-sm">Speichern</button>
        </div>
      </div>

      <div class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-6 shadow-sm space-y-3 max-w-2xl">
        <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">Verbindung testen <HelpHint text="Spielt den kompletten Login mit den gespeicherten Einstellungen durch (Bind, Suche, Gruppen). Es wird dabei kein Benutzer angelegt." /></h2>
        <p class="text-xs text-slate-400">Mit Benutzername und Passwort wird der komplette Login (Bind, Suche, Gruppen) durchgespielt – es wird kein Benutzer angelegt. Vorher speichern.</p>
        <div class="grid grid-cols-2 gap-3">
          <input v-model="test.username" placeholder="AD-Benutzer" autocomplete="off" :class="inp" />
          <input v-model="test.password" type="password" placeholder="Passwort" autocomplete="new-password" :class="inp" />
        </div>
        <button @click="runTest" class="bg-slate-600 hover:bg-slate-700 text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors">Testen</button>
        <div v-if="testResult" class="text-sm space-y-1">
          <div :class="testResult.ok ? 'text-green-600' : 'text-red-500'" class="font-medium">{{ testResult.ok ? 'OK' : 'Fehlgeschlagen' }}<span v-if="testResult.result"> ({{ testResult.result }})</span></div>
          <div v-for="(s, i) in testResult.steps" :key="i" class="font-mono text-xs"
               :class="s.ok ? 'text-slate-600 dark:text-slate-300' : 'text-red-500'">
            {{ s.ok ? '✔' : '✘' }} {{ s.step }}<span v-if="s.detail" class="text-slate-400"> — {{ s.detail }}</span>
          </div>
          <div v-if="testResult.user" class="text-xs text-slate-500 dark:text-slate-400">
            Rolle: {{ testResult.user.role }} · {{ testResult.user.full_name }} {{ testResult.user.email }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, watch } from 'vue'
import { helpContext } from '../content/helpContext.js'
import { api } from '../api.js'
import HelpHint from '../components/HelpHint.vue'

const inp = 'w-full bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-2 text-sm text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors'

const tabs = [{ id: 'users', label: 'Benutzer' }, { id: 'ldap', label: 'AD / LDAP' }]
const activeTab = ref('users')
watch(activeTab, t => { helpContext.value = t }, { immediate: true })       // Hilfe-Panel zeigt den Text zum Tab
onUnmounted(() => { helpContext.value = '' })
const users = ref([])
const msg = ref('')
const msgErr = ref(false)
const nu = reactive({ username: '', password: '', role: 'viewer', full_name: '', email: '' })

function note(text, err = false) {
  msg.value = text; msgErr.value = err
  setTimeout(() => { if (msg.value === text) msg.value = '' }, 5000)
}
const fail = (e, fallback) => note(e.response?.data?.detail || fallback, true)
const fmt = (ts) => ts ? new Date(ts * 1000).toLocaleString('de-DE') : '–'

async function load() { try { users.value = await api.users() } catch (e) { fail(e, 'Laden fehlgeschlagen') } }

async function create() {
  try {
    await api.createUser({ ...nu })
    nu.username = ''; nu.password = ''; nu.full_name = ''; nu.email = ''; nu.role = 'viewer'
    note('Benutzer angelegt'); await load()
  } catch (e) { fail(e, 'Anlegen fehlgeschlagen') }
}
async function setRole(u, role) {
  try { await api.updateUser(u.id, { role }); note(`Rolle von ${u.username}: ${role}`) } catch (e) { fail(e, 'Rolle ändern fehlgeschlagen') }
  await load()
}
async function setActive(u, active) {
  try { await api.updateUser(u.id, { active }); note(`${u.username} ${active ? 'aktiviert' : 'deaktiviert'}`) } catch (e) { fail(e, 'Ändern fehlgeschlagen') }
  await load()
}
async function resetPw(u) {
  const pw = window.prompt(`Neues Passwort für ${u.username} (min. 8 Zeichen):`)
  if (!pw) return
  try { await api.resetPassword(u.id, pw); note(`Passwort von ${u.username} gesetzt, Sitzungen beendet`) } catch (e) { fail(e, 'Passwort setzen fehlgeschlagen') }
}
async function revoke(u) {
  try { await api.revokeSessions(u.id); note(`Sitzungen von ${u.username} beendet`) } catch (e) { fail(e, 'Fehlgeschlagen') }
}
async function remove(u) {
  if (!window.confirm(`Benutzer ${u.username} löschen?`)) return
  try { await api.deleteUser(u.id); note(`${u.username} gelöscht`) } catch (e) { fail(e, 'Löschen fehlgeschlagen') }
  await load()
}

// ── LDAP ──
const ldap = reactive({})
const ldapInstalled = ref(null)
const fields = [
  { key: 'ldap_url', label: 'Server-URL(s)', ph: 'ldaps://dc1.example:636 ldaps://dc2.example:636', hint: 'Mehrere durch Leerzeichen trennen – Failover nur bei Verbindungsproblemen.' },
  { key: 'ldap_domain', label: 'Domäne (UPN-Bind)', ph: 'example.com', hint: 'Anmeldung als benutzer@domäne – kein Service-Konto nötig.' },
  { key: 'ldap_base_dn', label: 'Base DN', ph: 'DC=corp,DC=example,DC=com' },
  { key: 'ldap_user_filter', label: 'Benutzerfilter', ph: '(sAMAccountName={username})' },
  { key: 'ldap_required_group', label: 'Pflichtgruppe (DN, leer = alle)', ph: 'CN=…,OU=…,DC=…' },
  { key: 'ldap_admin_group', label: 'Admin-Gruppe (DN)', ph: 'CN=…,OU=…,DC=…', hint: 'Mitglieder werden admin; ohne Angabe bleibt die in der WebUI vergebene Rolle.' },
  { key: 'ldap_ca_file', label: 'CA-Datei (leer = System-Zertifikate)', ph: '/etc/ssl/certs/ca-certificates.crt' },
  { key: 'ldap_tls_verify', label: '', type: 'bool', hint: 'LDAPS-Zertifikat prüfen (empfohlen)' },
  { key: 'ldap_nested_groups', label: '', type: 'bool', hint: 'Verschachtelte Gruppen auflösen' },
]
const BOOLS = ['ldap_enabled', 'ldap_tls_verify', 'ldap_nested_groups']

async function loadLdap() {
  try {
    const s = await api.ldapSettings()
    ldapInstalled.value = s.ldap3_installed
    for (const [k, v] of Object.entries(s)) ldap[k] = BOOLS.includes(k) ? v === 'true' : v
    ldap.enabled = ldap.ldap_enabled
  } catch (e) { fail(e, 'LDAP-Einstellungen laden fehlgeschlagen') }
}
async function saveLdap() {
  const body = {}
  for (const f of fields) body[f.key] = ldap[f.key]
  body.ldap_enabled = !!ldap.enabled
  try { await api.putLdapSettings(body); note('LDAP-Einstellungen gespeichert'); await loadLdap() } catch (e) { fail(e, 'Speichern fehlgeschlagen') }
}
const test = reactive({ username: '', password: '' })
const testResult = ref(null)
async function runTest() {
  testResult.value = null
  try { testResult.value = await api.ldapTest(test.username, test.password) } catch (e) { fail(e, 'Test fehlgeschlagen') }
}

onMounted(() => { load(); loadLdap() })
</script>
