<template>
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 px-4"
       @click.self="$emit('close')" @keydown.esc="$emit('close')" tabindex="-1" ref="overlay">
    <div class="w-full max-w-md bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl shadow-xl overflow-hidden"
         role="dialog" aria-modal="true" aria-label="Mein Profil">

      <!-- Kopf -->
      <div class="flex items-center justify-between px-5 py-3 border-b border-slate-100 dark:border-slate-700">
        <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">Mein Profil</h2>
        <button @click="$emit('close')" class="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors" title="Schließen (Esc)">
          <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
          </svg>
        </button>
      </div>

      <div class="px-5 py-4 space-y-4">
        <!-- Identität -->
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-full bg-ks-600 text-white flex items-center justify-center text-base font-semibold flex-shrink-0">
            {{ (me.username || '?')[0].toUpperCase() }}
          </div>
          <div class="min-w-0">
            <div class="text-sm font-medium text-slate-800 dark:text-slate-100 truncate">
              {{ me.username }}<span v-if="me.full_name" class="text-slate-400 font-normal"> · {{ me.full_name }}</span>
            </div>
            <div class="flex items-center gap-2 mt-0.5 flex-wrap">
              <span class="text-[11px] px-2 py-0.5 rounded-full"
                :class="me.role === 'admin' ? 'bg-ks-100 text-ks-700 dark:bg-ks-900/40 dark:text-ks-300' : 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300'">{{ me.role }}</span>
              <span class="text-[11px] px-2 py-0.5 rounded-full"
                :class="isLdap ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300' : 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300'">{{ isLdap ? 'AD' : 'lokal' }}</span>
              <span v-if="me.email" class="text-xs text-slate-400 truncate">{{ me.email }}</span>
            </div>
          </div>
        </div>

        <hr class="border-slate-100 dark:border-slate-700" />

        <!-- Passwort -->
        <div class="space-y-3">
          <h3 class="text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide flex items-center gap-1.5">
            Passwort ändern
            <HelpHint text="Gilt nur für lokale Konten. Beim Ändern werden alle anderen Sitzungen dieses Kontos beendet, du bleibst hier angemeldet." />
          </h3>

          <p v-if="isLdap" class="text-sm text-slate-500 dark:text-slate-400 bg-slate-50 dark:bg-slate-700/40 rounded-lg px-3 py-2">
            Dieses Konto kommt aus dem Active Directory – das Passwort wird dort geändert.
          </p>

          <template v-else>
            <p v-if="msg" class="text-sm rounded-lg px-3 py-2"
               :class="msgErr ? 'bg-red-50 dark:bg-red-900/30 text-red-600 dark:text-red-300' : 'bg-green-50 dark:bg-green-900/30 text-green-700 dark:text-green-300'">{{ msg }}</p>

            <div>
              <label class="block text-xs font-medium text-slate-400 uppercase tracking-wide mb-1">Aktuelles Passwort</label>
              <input ref="firstField" v-model="current" :type="show ? 'text' : 'password'" autocomplete="current-password" :class="inp" @keyup.enter="save" />
            </div>
            <div>
              <label class="block text-xs font-medium text-slate-400 uppercase tracking-wide mb-1">Neues Passwort</label>
              <input v-model="next" :type="show ? 'text' : 'password'" autocomplete="new-password" :class="inp" @keyup.enter="save" />
              <p class="text-[11px] mt-1" :class="next && next.length < MIN_LEN ? 'text-red-500' : 'text-slate-400'">
                Mindestens {{ MIN_LEN }} Zeichen
              </p>
            </div>
            <div>
              <label class="block text-xs font-medium text-slate-400 uppercase tracking-wide mb-1">Neues Passwort bestätigen</label>
              <input v-model="confirm" :type="show ? 'text' : 'password'" autocomplete="new-password" :class="[inp, confirm && next !== confirm ? 'border-red-400 dark:border-red-500' : '']" @keyup.enter="save" />
              <p v-if="confirm && next !== confirm" class="text-[11px] text-red-500 mt-1">Passwörter stimmen nicht überein</p>
            </div>
            <label class="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400 cursor-pointer select-none">
              <input v-model="show" type="checkbox" class="rounded border-slate-300 text-ks-600 focus:ring-ks-500" />
              Passwörter anzeigen
            </label>
          </template>
        </div>
      </div>

      <!-- Fuß -->
      <div class="flex items-center justify-end gap-3 px-5 py-3 border-t border-slate-100 dark:border-slate-700 bg-slate-50/60 dark:bg-slate-800">
        <button @click="$emit('close')" class="text-sm text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors">Schließen</button>
        <button v-if="!isLdap" @click="save" :disabled="!canSave"
          class="bg-ks-600 hover:bg-ks-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors shadow-sm">
          {{ saving ? 'Speichern…' : 'Passwort ändern' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { api, setToken, getUser } from '../api.js'
import HelpHint from './HelpHint.vue'

const emit = defineEmits(['close'])

const MIN_LEN = 8     // wie im Backend (settings.min_password_len)
const inp = 'w-full bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-2 text-sm text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors'

const me      = ref({ ...getUser() })
const isLdap  = computed(() => me.value.source === 'ldap')
const current = ref('')
const next    = ref('')
const confirm = ref('')
const show    = ref(false)
const saving  = ref(false)
const msg     = ref('')
const msgErr  = ref(false)
const firstField = ref(null)
const overlay = ref(null)

const canSave = computed(() =>
  !saving.value && !!current.value && next.value.length >= MIN_LEN && next.value === confirm.value
)

async function save() {
  if (!canSave.value) return
  msg.value = ''
  if (next.value === current.value) { msgErr.value = true; msg.value = 'Das neue Passwort muss sich vom aktuellen unterscheiden'; return }
  saving.value = true
  try {
    const res = await api.changePassword(current.value, next.value)
    if (res.token) setToken(res.token)      // alle anderen Sitzungen sind beendet, dieses Token gilt weiter
    current.value = next.value = confirm.value = ''
    show.value = false
    msgErr.value = false; msg.value = 'Passwort geändert. Alle anderen Sitzungen wurden beendet.'
  } catch (e) {
    msgErr.value = true
    msg.value = e.response?.data?.detail || 'Fehler beim Ändern des Passworts'
  } finally { saving.value = false }
}

function onKey(e) { if (e.key === 'Escape') emit('close') }

onMounted(async () => {
  window.addEventListener('keydown', onKey)
  try { me.value = { ...me.value, ...(await api.me()) } } catch {}      // frische Daten (Anzeigename, E-Mail)
  await nextTick()
  firstField.value?.focus()
})
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>
